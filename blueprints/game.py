"""Partidas: criação (bot/PvP/link), fila ranqueada, lances, relógios,
empate/takeback/revanche, chat da partida, replay e análise.

Invariantes que toda rota daqui respeita:
- liquidação (rating/moedas/selo/missões) acontece uma única vez, com
  guarda de status/histórico na escrita;
- o bot pensa FORA da transação de escrita e o lance é reaplicado com
  conferência de histórico/vez (Beta 76/77);
- relógio é do servidor: bandeira caída liquida antes de qualquer ação;
- dado corrompido do banco nunca vira 500 (core/sanitize.py).
"""
import logging
import time
import json
import hashlib
import random
import re
import secrets
import threading
import unicodedata
import chess
import chess.pgn
from flask import Blueprint, after_this_request, jsonify, request, session
from core.db import begin_scoped_transaction, get_db, get_db_connection, cleanup_ephemeral_sessions, lock_user_games_pair, insert_game, block_between, resolve_user_ban_status, release_request_db  # Beta 289 (500#141): bloqueio social tambem no join por link  # Beta 166 (300#41/#95): INSERT de partida unico  # Volta do juiz 348 (J1): devolver a conexao antes de esperar/pensar
from core.security import (
    rate_limit, has_uci_format, has_valid_fen, parse_bounded_integer,
    google_account_is_linked, consume_global_budget,  # Beta 289 (500#204)
)
from core.engine import (
    check_fide_end_conditions, check_timeout_fide, claimable_draw_reason, mate_possible,
    get_bot_move_fide, EngineBusyError, ENGINE_SLOTS,  # Beta 289 (500#204)
    categorize_time_control, get_bot_strength_profile
)
from core.bot_identity import OFFICIAL_BOT_COUNTRIES, classic_bot_country
from core.moderation import restriction_for as _mod_restriction, restriction_error as _mod_restriction_error  # (C)
from core.constants import (
    CLASSIC_BONUS_BOTS, CLASSIC_BOT_NUMBER_MAX, CLASSIC_MODES, MISSION_DEFINITIONS,
    TIME_CONTROLS, DEFAULT_TIME_CONTROL, parse_time_control, canonical_time_control,
    is_preset_time_control,  # Beta 292: personalizado so em desafio
    SEAL_WINS_REQUIRED, BOT_SEALS, OFFICIAL_BOT_NAMES,
    OFFICIAL_BOT_RATINGS, BOT_SEAL_BY_NUMBER, BOT_NUMBER_BY_SEAL,
    CLASSIC_SEAL_BY_NUMBER,  # Beta 349: Bermuda classico 31-41 conta titulo
    NEW_ACCOUNT_RATING,  # Beta 185 (300#100): rating reserva unico (400)
    NAME_EFFECT_ITEMS,  # Beta 358: nome colorido no cabecalho
)
from core.analysis import (
    CATEGORIES, PRECISION_VERSION, analysis_cache_versions_match,
)
from core.rating import (
    settle_pvp_ratings, settle_bermuda_rating, settle_bermuda_pvp_rating,
    ensure_bermuda_profiles, describe_ratings, get_rating_summary, clamp_bot_rating,  # Beta 105: faixa de rating de bot
    pair_rating_factor,  # Beta 351: antifarm da previsao de rating
    BOT_RATING_MIN, BOT_RATING_MAX, RATING_PRE_NOT_READ, online_class_mode, online_profile_rating,  # Beta 186 (300#100): faixa valida unica do rating de bot (200..3000); Beta 327: sentinela de leitura previa do poll
)
from core.sanitize import safe_float as _safe_float, safe_int as _safe_int, as_text as _as_text, json_dict as _json_dict, text_field as _text_field  # Beta 99: text_field  # Beta 95: helpers únicos (antes copiados em 6 módulos)
from core.identity import display_name_of, banner_of, frame_of, name_effect_of  # Beta 294: nome/capa/moldura atuais (Beta 330: player_identities saiu — ultimo uso era o /game/active, agora fundido na SELECT)
from core.daily_missions import add_daily_progress  # Beta 294: missoes do dia
from core.pentacoin import is_reserved_sticker_text, resolve_sticker  # Ciclo 2: adesivos no chat da partida
from core.bot_tournament import (  # Torneio contra bots: avanco idempotente + travas
    advance_tournament_for_game, is_active_tournament_game,
    tournament_for_game,
)
from core.online_tournament import (  # Beta 352: torneio online
    advance_for_game as advance_online_tournament_for_game,
    is_active_online_tournament_game,
    tournament_for_game as online_tournament_for_game,
)
from core.seals import (  # Beta 349: selo numa fonte so (core/seals.py)
    SEAL_FINISHED_STATUSES, SEAL_REAL_GAME_MIN_PLIES,
    award_bot_seal_if_earned as _award_bot_seal_if_earned,
    history_replays_to_fen as _seal_history_replays_to_fen,
    seal_for_game_fields,
)

game_bp = Blueprint('game', __name__)

# Beta 182 (MELHORIAS_300 #100, parcial): tetos de requisicao das 23
# rotas de partida numa fonte so, com os MESMOS valores de antes.
# Polling legitimo (state/chat/status) tem teto alto; acao que grava
# ou liquida (criar/entrar/lance/empate/revanche) tem teto baixo,
# so anti-martelada. Mudar um teto e mudar a constante aqui.
GAME_RATE_WINDOW_SECONDS = 60  # janela (s) de todos os tetos abaixo
GAME_CREATE_RATE_LIMIT = 20  # criar partida por janela
GAME_JOIN_RATE_LIMIT = 20  # entrar em partida por janela
GAME_RANKED_QUEUE_JOIN_RATE_LIMIT = 10  # entrar na fila ranqueada
GAME_RANKED_QUEUE_STATUS_RATE_LIMIT = 90  # polling da fila ranqueada
GAME_RANKED_QUEUE_LEAVE_RATE_LIMIT = 20  # sair da fila ranqueada
GAME_ABORT_RATE_LIMIT = 10  # abortar partida por janela
GAME_REMATCH_REQUEST_RATE_LIMIT = 10  # pedir revanche por janela
GAME_REMATCH_RESPOND_RATE_LIMIT = 15  # responder revanche por janela
GAME_ACTIVE_RATE_LIMIT = 60  # listar partida ativa por janela
GAME_RESTORE_RATE_LIMIT = 6  # restaurar partida por janela (raro)
GAME_STATE_RATE_LIMIT = 180  # polling do estado da partida
GAME_MOVE_RATE_LIMIT = 60  # lances por janela (ritmo rapido legitimo)
GAME_RESIGN_RATE_LIMIT = 20  # desistencias por janela
GAME_CLAIM_DRAW_RATE_LIMIT = 20  # reclamacoes de empate por janela
GAME_DRAW_OFFER_RATE_LIMIT = 20  # ofertas de empate por janela
GAME_REPLAY_RATE_LIMIT = 40  # replays por janela
GAME_ANALYSIS_POSITION_RATE_LIMIT = 30  # analises de posicao avulsa
GAME_ANALYSIS_RATE_LIMIT = 10  # analises de partida inteira (caras)
GAME_CHAT_LIST_RATE_LIMIT = 90  # polling do chat da partida
GAME_CHAT_SEND_RATE_LIMIT = 30  # mensagens do chat da partida
GAME_TAKEBACK_RATE_LIMIT = 20  # pedidos de desfazer lance
GAME_CLAIM_TIMEOUT_RATE_LIMIT = 60  # reclamacoes de bandeira caida
GAME_BOT_MOVE_RATE_LIMIT = 30  # lances do bot pedidos por janela
# Beta 289 (500#204): orcamento GLOBAL do motor p/ trabalho opcional
# (analise de partida/posicao e dica), somando TODAS as contas: o teto
# por conta nao impedia alts de saturarem os slots e deixarem a
# partida contra bot sem motor. Unidades por minuto de processo:
# partida inteira (ate ~30 s de motor) paga 20, posicao ~1 s paga 3,
# dica paga 2; teto 120 = no maximo 6 analises inteiras/min no
# agregado. Cache nao paga (so calculo novo consome). Lance do bot em
# partida NAO entra: jogar e o produto, analise/dica e opcional.
GAME_ENGINE_GLOBAL_BUDGET_UNITS = 120
GAME_ENGINE_BUDGET_COST_ANALYSIS = 20
GAME_ENGINE_BUDGET_COST_POSITION = 3
GAME_ENGINE_BUDGET_COST_HINT = 2

# Beta 153 (MELHORIAS_300 #51/#101): colunas da linha de partida numa
# lista explicita unica, em vez de SELECT * nos caminhos quentes
# (state/move/resign/draw/takeback/timeout/abort/dica/fila). Com *,
# toda coluna nova no schema mudava o payload lido sem ninguem
# decidir; agora coluna nova so entra aqui de proposito, e o teste
# confere esta lista contra o schema real (PRAGMA table_info).
# A ordem espelha o CREATE TABLE + ALTERs de core/db.py.
_GAME_ROW_COLUMNS = (
    'id, white_user, black_user, creator_user, creator_color, '
    'game_type, time_initial, time_increment, white_time, black_time, '
    'last_move_time, fen, history, turn, status, winner, '
    'termination_reason, bot_number, bot_rating, bot_seal, '
    'classic_mode, classic_bot_number, rated, draw_offered_by, '
    'created_at, updated_at, takeback_requested_by, restored, '
    'assisted, draw_offer_count, draw_offer_history_len, '
    'lag_credit_white, lag_credit_black'
)
logger = logging.getLogger('capybara_game')  # Beta 116: esgotamento de guarda otimista nao some em silencio

# Beta 115: status encerrados conhecidos. Replay/análise/revanche só
# liberam para estes (fail-closed): status desconhecido/corrompido
# ('xyz', legado) antes passava como "encerrada" e liberava avaliação
# de partida em andamento (oráculo) e revanche indevida.
FINISHED_STATUSES = frozenset({
    'checkmate', 'stalemate', 'insufficient_material', 'dead_position',
    'seventy_five_moves', 'fivefold_repetition', 'threefold_repetition',
    'fifty_moves', 'draw_agreed', 'draw', 'resigned', 'timeout', 'aborted',
    'finished',  # legado genérico de partida encerrada
})
# Beta 116: selo só conta vitória em status encerrado conhecido, sem
# 'aborted' (antes NOT IN era fail-open: status desconhecido contava).
# Beta 349: a whitelist mora em core/seals.py (fonte unica do selo);
# este apelido fica p/ quem ja lia daqui.
_SEAL_FINISHED_STATUSES = SEAL_FINISHED_STATUSES

# Beta 118: teto de relogio gravado. Linha corrompida com white_time
# gigante (1e9) ia ao payload e a bandeira nunca caia; o teto espelha o
# do historico normalizado (86400 s = 24 h, acima de qualquer ritmo
# 7200+60 legitimo acumulado) e o piso segue 0.
_CLOCK_CAP_SECONDS = 86400.0
# Tolerancia de relogio do servidor: last_move_time ate 5 s no futuro e
# ruido; alem disso e dado corrompido e congela o relogio para sempre
# (elapsed = max(0, now - futuro) = 0 em todo poll).
_LAST_MOVE_FUTURE_SKEW = 5.0

# Beta 183 (MELHORIAS_300 #100, parcial): saneamento de ritmo e do
# historico gravado numa fonte so, com os MESMOS valores de antes.
# Ritmo: inicial 0 (sem relogio) ou 10..7200 s; incremento 0..60 s
# (faixa da criacao em parse_time_control). Relogio gravado: piso
# -0,5 s (a graca, ver _capped_clock) e teto _CLOCK_CAP_SECONDS.
# Historico: texto cru de ate 128 KiB entra no cache de normalizado;
# no maximo 10000 itens sobrevivem, campos uci/san/turn cortados em
# 5/32/1 chars, relogios por item no teto com 3 casas, e so
# historico normalizado de ate 1000 itens fica residente no cache.
GAME_CLOCK_FLOOR_SECONDS = -0.5  # piso do relogio gravado (a graca)
GAME_TIME_INITIAL_MIN_SECONDS = 10  # menor ritmo inicial com relogio
GAME_TIME_INITIAL_MAX_SECONDS = 7200  # maior ritmo inicial (2 h)
GAME_TIME_INCREMENT_MAX_SECONDS = 60  # maior incremento por lance
GAME_HISTORY_RAW_MAX_CHARS = 131072  # texto cru maximo p/ cache (128 KiB)
GAME_HISTORY_MAX_ITEMS = 10000  # itens maximos do historico normalizado
GAME_HISTORY_UCI_MAX_CHARS = 5  # lance UCI: e2e4 / e7e8q
GAME_HISTORY_SAN_MAX_CHARS = 32  # notacao SAN maxima por item
GAME_HISTORY_TURN_MAX_CHARS = 1  # vez por item: w/b
GAME_HISTORY_CACHE_STORE_MAX_ITEMS = 1000  # teto p/ guardar no cache
GAME_HISTORY_CLOCK_DECIMALS = 3  # casas dos relogios por item
# Beta 212 (MELHORIAS_300 #100, parcial): casas decimais do
# relogio exibido no payload numa fonte so, com o MESMO valor
# de antes (1 casa: decimo de segundo na tela). Os relogios
# por item do historico seguem com 3 casas literais de
# proposito: o nome delas ja existia no dump travado da
# Beta 185 e trocar os literais pelo nome mudaria esse AST
# sem ganho.
GAME_CLOCK_DISPLAY_DECIMALS = 1  # casas do relogio exibido no payload

# Beta 184 (MELHORIAS_300 #100, parcial): tempos do resgate do bot
# no /state numa fonte so, com os MESMOS valores de antes. Bot
# parado ha mais de 7 s joga na consulta; com o relogio dele em
# ate 15 s o resgate espera so 2 s (7 s podia custar a bandeira);
# Beta 294: o desconto do relogio do bot NAO tem teto -- teto
# devolvia tempo pensado (10+5: pensou 10 s, relogio saltava de
# 9:50 pra 10:05 em vez de fechar 9:55; relato do Gabriel).
GAME_BOT_RESCUE_LOW_CLOCK_SECONDS = 2.0  # espera do resgate com relogio baixo
GAME_BOT_RESCUE_LOW_CLOCK_THRESHOLD_SECONDS = 15  # relogio do bot ate aqui e baixo
GAME_BOT_RESCUE_IDLE_SECONDS = 4.0  # Beta 298: bot parado ha mais que isto e resgatado (lease evita duplicar)

# Beta 197 (MELHORIAS_300 #100, parcial): teto da varredura de
# partidas ativas da guarda de analise e padrao de ritmo dos
# payloads de lista/detalhe numa fonte so, com os MESMOS
# valores de antes. A varredura busca 301 linhas no SQL (literal
# de proposito, como o LIMIT do chat da Beta 194) e bloqueia a
# analise quando passa do teto; ritmo corrompido/zerado na
# lista e no detalhe cai para 180 s + 2 s.
GAME_ANALYSIS_ACTIVE_SCAN_MAX = 300  # ativas na varredura ate aqui nao bloqueiam
GAME_PAYLOAD_DEFAULT_TIME_INITIAL_SECONDS = 180  # ritmo inicial padrao do payload
GAME_PAYLOAD_DEFAULT_TIME_INCREMENT_SECONDS = 2  # incremento padrao do payload
# Beta 198 (MELHORIAS_300 #100, parcial): tentativas da guarda
# otimista das missoes, lotes da limpeza legada ao entrar na fila
# e teto do cabecalho PGN numa fonte so, com os MESMOS valores de
# antes. O progresso de missao relê e recalcula ate 10 vezes
# quando a escrita guardada nao casa (Beta 65/72); a limpeza de
# partidas legadas processa no maximo 10 lotes de 20 (o LIMIT 20
# do SQL segue literal de proposito) = 200 por entrada na fila;
# o cabecalho PGN corta em 120 caracteres apos limpar controles.
GAME_MISSION_PROGRESS_RETRY_ATTEMPTS = 10  # releituras da guarda otimista de missao
GAME_LEGACY_CLEANUP_BATCHES_MAX = 10  # lotes de limpeza legada por entrada na fila
GAME_PGN_HEADER_MAX_CHARS = 120  # caracteres do cabecalho PGN apos a limpeza
# Beta 199 (MELHORIAS_300 #100, parcial): teto do cache de
# assinaturas do motor, prefixo do hash do avatar do adversario
# e prefixo da data do PGN numa fonte so, com os MESMOS valores
# de antes. O cache de assinaturas limpa inteiro ao passar do
# teto (assinatura por funcao, Beta 136); o hash do avatar vai
# com 16 caracteres hexadecimais no poll (Beta 138); a data do
# cabecalho PGN usa os 10 primeiros caracteres de created_at.
GAME_BOT_SIGNATURE_CACHE_MAX = 8  # assinaturas do motor ate limpar o cache
GAME_AVATAR_HASH_PREFIX_CHARS = 16  # hex do hash do avatar no poll
GAME_PGN_DATE_PREFIX_CHARS = 10  # primeiros caracteres da data no PGN
# Beta 200 (MELHORIAS_300 #100, parcial): tempo de calculo do
# bot, meios-lances minimos da guarda de empate reivindicavel
# e cota de abortos em fonte so, com os MESMOS valores de
# antes. O think_ms do motor corta em 10 s; a guarda so monta
# o tabuleiro com 8 meios-lances (tripla repeticao exige ao
# menos isso); a cota de abortos e 7 em 24 h, e o restante
# depois do aborto recem-gravado parte da base 6. O texto do
# erro 429 mantem o numero na mensagem, como os LIMIT do SQL.
# O piso 10 das moedas PvP segue literal no caminho do selo
# (mesmo valor de PVP_COINS_MIN_PLIES, definido mais abaixo).
GAME_BOT_THINK_MAX_MS = 10000  # teto do tempo de calculo do bot (ms)
GAME_CLAIMABLE_DRAW_MIN_PLIES = 8  # meios-lances minimos p/ montar o tabuleiro
GAME_ABORT_QUOTA_24H = 7  # abortos por jogador em 24 h ate o 429
GAME_ABORT_REMAINING_AFTER_CONSUME_BASE = 6  # base do restante apos consumir a cota

# Beta 205 (MELHORIAS_300 #100, parcial): dica de nova consulta
# quando o lance do bot ainda nao persistiu e prefixo de FEN
# da busca por posicao, numa fonte so, com os MESMOS valores
# de antes. O retry_after_ms de 1000 ms e o intervalo que o
# cliente espera antes de consultar o estado de novo; o
# prefixo de 32 caracteres e o trecho do FEN comparado no
# SQL (substr(..., 1, 32) segue literal no SQL, como os
# LIMIT, e casa com esta constante no lado Python).
GAME_BOT_PENDING_RETRY_AFTER_MS = 1000  # espera indicada quando o lance do bot nao persistiu (ms)
GAME_FEN_PREFIX_CHARS = 32  # caracteres do prefixo do FEN na busca por posicao
# Beta 207 (MELHORIAS_300 #100, parcial): campos do FEN comparados
# na reconstrucao do historico, com o MESMO valor de antes. A
# comparacao usa os 4 primeiros campos (pecas, vez, roque e
# en passant) nos dois caminhos de reconstrucao.
GAME_FEN_COMPARE_FIELD_COUNT = 4  # campos iniciais do FEN comparados na reconstrucao

# Beta 206 (MELHORIAS_300 #100, parcial): divisor ms->s numa
# fonte so, com o MESMO valor de antes. As conversoes de
# milissegundos do motor/relógio para segundos (pensamento do
# bot, crédito de lag e desconto do resgate) dividem pelo
# mesmo 1000.0; os * 86400 dentro do SQL seguem literais de
# proposito, como os LIMIT.
GAME_MS_PER_SECOND = 1000.0  # divisor ms->s das conversoes de tempo do motor
# Beta 214 (MELHORIAS_300 #100, parcial): divisor do ritmo
# inicial (segundos por minuto) do orcamento de lag numa
# fonte so, com o MESMO valor de antes (60.0). O orcamento
# e 1 s por minuto de relogio inicial; os * 86400 dentro do
# SQL seguem literais de proposito, como os LIMIT.
GAME_LAG_SECONDS_PER_MINUTE = 60.0  # segundos por minuto do ritmo inicial


# Beta 185 (MELHORIAS_300 #100, parcial): faixa da fila ranqueada
# e clamp de rating plausivel numa fonte so, com os MESMOS
# valores de antes. A faixa padrao e -100/+200 em volta do
# rating; offset alem do limiar aberto vira sem teto naquele
# lado (gravado como o teto de rating). Rating corrompido fora
# da faixa plausivel e clampado para parear/liquidar.
GAME_RANKED_MIN_OFFSET_DEFAULT = -100  # faixa padrao para baixo
GAME_RANKED_MAX_OFFSET_DEFAULT = 200  # faixa padrao para cima
GAME_RANKED_MIN_OFFSET_FLOOR = -100000  # piso aceito do min_offset
GAME_RANKED_MIN_OFFSET_CEILING = 200  # teto aceito do min_offset
GAME_RANKED_MAX_OFFSET_FLOOR = -300  # piso aceito do max_offset
GAME_RANKED_MAX_OFFSET_CEILING = 100000  # teto aceito do max_offset
GAME_RANKED_OPEN_OFFSET_THRESHOLD = 9999  # |offset| ate aqui e faixa aberta
# Beta 292 (regra do Gabriel): tempo personalizado SO em convite
# de desafio direto e em desafio por link. Bot/Bermuda/fila/clube/
# restore so ritmo pronto (is_preset_time_control); a fila ja era
# assim desde a Beta 289 (500#120), agora vale para todo o resto.
# (TIME_CONTROLS). Ritmo personalizado obscuro (ex.: 173,7) era um
# canal privado: duas contas combinadas entravam no mesmo ritmo raro
# e se encontravam na fila valendo rating/moedas, sem enfrentar
# ninguem. Decisao (delegada por Gabriel, melhor UX): o ritmo
# personalizado continua valendo contra bot, link e desafio direto
# (onde o adversario e escolhido de proposito); so a fila ranqueada,
# que promete adversario sorteado, fica nos ritmos prontos -- e quem
# escolhe um ritmo pronto encontra gente mais rapido, porque a fila
# nao se fragmenta em ritmos raros.
GAME_RANKED_MAX_RATING_CAP = 2147483647  # teto do max_rating gravado (sem teto)
GAME_RATING_PLAUSIBLE_MIN = 100  # piso do rating plausivel
GAME_RATING_PLAUSIBLE_MAX = 10000  # teto do rating plausivel

# Beta 186 (MELHORIAS_300 #100, parcial): padrao de rating de bot
# e reserva de perfil classico numa fonte so, com os MESMOS
# valores de antes. A faixa valida (200..3000) ja vivia nomeada
# em core.rating (BOT_RATING_MIN/MAX, reusados acima); o padrao
# 500 e o rating do bot quando o pedido/banco nao traz um valido,
# e a reserva 1200 e o rating do perfil classico desconhecido ou
# corrompido (NULL defensivo da Beta 72, clamp da Beta 121).
GAME_BOT_RATING_DEFAULT = 500  # rating de bot padrao (pedido/banco invalido)
GAME_PROFILE_RATING_FALLBACK = 1200  # rating reserva do perfil classico

# Beta 187 (MELHORIAS_300 #100, parcial): tetos de criacao de partida
# numa fonte so, com os MESMOS valores de antes (3 ativas; ativas +
# waiting do criador ate 10). Valem para a leitura rapida e para a
# conferencia dentro da transacao escopada do /game/create.
GAME_ACTIVE_GAMES_MAX = 3  # partidas ativas simultaneas por jogador
GAME_CREATION_PENDING_MAX = 10  # ativas + waiting do criador na criacao
# Beta 190 (MELHORIAS_300 #100, parcial): faixas do numero do bot
# numa fonte so, com os MESMOS valores de antes. Bots 1..12 sao os
# oficiais (RESTORE_OFFICIAL_RATINGS); a partir de 701 comecam os
# bonus do catalogo classico (CLASSIC_BOT_NUMBER_MAX segue valendo).
GAME_BOT_OFFICIAL_MAX_NUMBER = 13  # Beta 295: Mendes (13) oficial jogavel na aba Bots
GAME_BOT_BONUS_MIN_NUMBER = 701  # primeiro bot bonus do catalogo

# Beta 191 (MELHORIAS_300 #100, parcial): tetos do restore e da
# trava de analise numa fonte so, com os MESMOS valores de antes.
# O restore aceita no maximo 600 lances guardados pelo navegador;
# ate 2 meios-lances e abertura publica (teoria), acima disso
# vale a guarda anti-oraculo. A trava de analise espera no
# maximo 50 s (o orcamento total e 30 s) antes do 503 tratavel.
GAME_RESTORE_MAX_HISTORY_ITEMS = 600  # lances maximos aceitos no restore
GAME_RESTORE_PUBLIC_THEORY_MAX_PLIES = 2  # ate aqui e teoria publica no restore
GAME_ANALYSIS_LOCK_TIMEOUT_SECONDS = 50.0  # espera maxima da trava de analise

# Piso de partida real (10 meios-lances validos) das missoes e
# do selo: vitoria curta repetida nao farma evento nem selo
# (mate real curto e a excecao conferida nos chamadores).
# Beta 349: o valor mora em core/seals.py (fonte unica do selo) e
# este apelido segue igual ao piso de moedas do bot.
GAME_REAL_GAME_MIN_PLIES = SEAL_REAL_GAME_MIN_PLIES
# Beta 349 (pedido do Gabriel): o teto de 2 vitorias/dia da Beta 289
# SAIU -- 3 vitorias limpas contra o mesmo bot liberam o titulo mesmo
# no mesmo dia. Vitoria limpa/anti-farm real (replay, piso de lances,
# assisted/restored fora) segue intacto em core/seals.py.
# Limiares dos eventos de missao contra bot: zebra por margem
# de rating, patamares de rating vencido, vitoria rapida,
# jogos ricos em capturas e jogos com xeques.
GAME_MISSION_UPSET_RATING_MARGIN = 200  # bot acima do perfil por isto e zebra
GAME_MISSION_RATING_1000 = 1000  # vitoria sobre bot de rating 1000+
GAME_MISSION_RATING_1500 = 1500  # vitoria sobre bot de rating 1500+
GAME_MISSION_RATING_2000 = 2000  # vitoria sobre bot de rating 2000+
GAME_MISSION_QUICK_WIN_MAX_PLAYER_MOVES = 20  # vitoria rapida: lances do jogador ate aqui
GAME_MISSION_CAPTURE_RICH_MIN_CAPTURES = 5  # jogo rico em capturas: capturas minimas
GAME_MISSION_CHECK_GAMES_MIN_CHECKS = 3  # jogo com xeques: xeques minimos

# Beta 193 (MELHORIAS_300 #100, parcial): limiares do aceite de
# empate do bot numa fonte so, com os MESMOS valores de antes.
# Ate 3 propostas por partida; o bot so aceita com pelo menos
# 10 meios-lances validos: com poucas pecas (ate 6 no total) e
# sem vantagem material, atras por 2 ou mais (sempre), material
# igual (sorteio de 1 byte ate 127) ou ate 2 de vantagem
# (sorteio ate 31). O sorteio usa segredo do servidor (Beta 129).
GAME_BOT_DRAW_OFFER_MAX_COUNT = 3  # propostas de empate por partida contra bot
GAME_BOT_DRAW_MIN_VALID_PLIES = 10  # meios-lances validos minimos p/ aceitar
GAME_BOT_DRAW_FEW_PIECES_MAX = 6  # com ate este total de pecas, empate sem vantagem
GAME_BOT_DRAW_BEHIND_MATERIAL_MAX = -2  # bot atras por isto ou mais: aceita sempre
GAME_BOT_DRAW_NOT_AHEAD_MATERIAL_MAX = 0  # bot sem vantagem material
GAME_BOT_DRAW_AHEAD_MATERIAL_MAX = 2  # bot ate esta vantagem: sorteio raro
GAME_BOT_DRAW_EVEN_DIGEST_MAX = 128  # byte do sorteio ate aqui (exclusivo) com material igual
GAME_BOT_DRAW_AHEAD_DIGEST_MAX = 32  # byte do sorteio ate aqui (exclusivo) com pequena vantagem
# Beta 211 (MELHORIAS_300 #100, parcial): tamanho do sorteio do
# empate contra bot numa fonte so, com o MESMO valor de antes —
# 1 byte de segredo do servidor por decisao (Beta 129); os tetos
# de comparacao do digest seguem logo acima.
GAME_BOT_DRAW_DIGEST_BYTES = 1  # bytes do sorteio do empate contra bot
# Beta 194 (300#100): tetos de leitura nomeados — mesmos valores de
# antes. O SQL do chat busca a pagina mais 1 linha (o +1 denuncia
# que ha mais paginas sem COUNT extra); o literal segue no SQL de
# proposito, trocar por f-string mudaria o AST travado das
# auditorias de backend sem ganho.
GAME_ANALYSIS_MAX_PLIES = 1000  # meios-lances maximos p/ avaliar partida de uma vez
GAME_CHAT_PAGE_SIZE = 100  # mensagens por pagina do chat da partida
# Beta 207 (MELHORIAS_300 #100, parcial): cursor maximo do poll
# do chat da partida, com o MESMO valor de antes (maior inteiro
# de 32 bits com sinal, teto de id aceito na leitura).
GAME_CHAT_AFTER_MAX = 2147483647  # cursor maximo aceito no poll do chat da partida
# Beta 195 (MELHORIAS_300 #100, parcial): bytes de entropia do id de
# partida e tetos da validacao de analise importada, numa fonte so.
GAME_ID_TOKEN_BYTES = 12  # bytes do token_urlsafe que gera o id da partida
GAME_ANALYSIS_IMPORT_PERCENT_MAX = 100  # teto de accuracy/win na analise importada (%)
GAME_ANALYSIS_IMPORT_CP_BOUND = 100000  # teto absoluto de cp na analise importada
GAME_ANALYSIS_IMPORT_MATE_BOUND = 1000  # teto absoluto de mate na analise importada
# Beta 207 (MELHORIAS_300 #100, parcial): tamanho maximo do icone
# de posicao/categoria na analise importada, com o MESMO valor
# de antes (glifo de um caractere, com folga para combinacoes).
GAME_ANALYSIS_ICON_MAX_CHARS = 4  # tamanho maximo do icone na analise importada
# Beta 208 (MELHORIAS_300 #100, parcial): tetos de leitura nomeados,
# com os MESMOS valores de antes — o tempo medido pelo cliente no
# lance (ate 1 h em ms; acima disto o cliente mente ou travou e a
# compensacao de lag e ignorada) e o tamanho de historico que o
# poll de estado aceita declarar (acima disto volta o integral).
GAME_MOVE_CLIENT_ELAPSED_MAX_MS = 3600000  # teto do tempo medido pelo cliente no lance (ms)
GAME_HISTORY_LEN_MAX = 100000  # teto do history_len declarado no poll de estado
# Beta 209 (MELHORIAS_300 #100, parcial): limiar de erro de
# servidor e tamanhos de token restantes nomeados, com os
# MESMOS valores de antes — resposta 5xx nao recebe o resumo de
# rating anexado; sufixo do nome de convidado, dono da lease do
# bot e sufixo do savepoint das missoes do bot seguem com os
# tamanhos de entropia de sempre.
GAME_SERVER_ERROR_STATUS_MIN = 500  # status HTTP a partir do qual e erro de servidor (5xx)
GAME_GUEST_NAME_TOKEN_BYTES = 9  # bytes do token_urlsafe no nome de convidado
GAME_BOT_LEASE_TOKEN_BYTES = 8  # bytes do token_hex do dono da lease do bot
GAME_BOT_MISSIONS_SAVEPOINT_TOKEN_BYTES = 6  # bytes do token_hex no nome do savepoint das missoes do bot
# Beta 210 (MELHORIAS_300 #100, parcial): assinatura FNV-1a do
# historico e cooldown do empate apos recusa nomeados, com os
# MESMOS valores de antes — offset, primo e mascara de 32 bits
# do calculo sobre uci,san,turn (mesmo calculo no JS do poll) e
# os 2 meios-lances de espera para propor empate de novo apos
# a recusa do bot.
GAME_HISTORY_SIGNATURE_FNV_OFFSET_BASIS = 0x811C9DC5  # base do FNV-1a de 32 bits da assinatura do historico
GAME_HISTORY_SIGNATURE_FNV_PRIME = 0x01000193  # primo do FNV-1a de 32 bits
GAME_HISTORY_SIGNATURE_MASK_32 = 0xFFFFFFFF  # mascara de 32 bits da assinatura do historico
GAME_DRAW_DECLINE_COOLDOWN_MIN_PLIES = 2  # meios-lances de espera apos recusa de empate do bot

def _capped_clock(value, default=0.0) -> float:
    """Relogio saneado: finito, entre 0 e o teto (BLOB decodificado)."""
    if isinstance(value, (bytes, bytearray, memoryview)):
        value = _as_text(value)
    # Beta 129 (500#106): piso -0,5 (a graca) em vez de 0 — o debito
    # dentro da graca fica gravado e e consumido uma vez, nao renovado
    # a cada lance com relogio zerado. Exibicao continua clampada em 0.
    return max(GAME_CLOCK_FLOOR_SECONDS,
               min(_safe_float(value, default), _CLOCK_CAP_SECONDS))

# Beta 121: ritmo gravado corrompido nao pode desligar a bandeira nem
# inflar o relogio. Faixa da criacao (parse_time_control): inicial 0 =
# sem relogio ou 10..7200; incremento 0..60. Negativo/1..9 e corrupcao
# e clampam para o piso 10 (bandeira continua existindo), nao para 0.
_TIME_SENTINEL = -987654321

def _clamp_time_initial(value, default=0) -> int:
    """time_initial saneado: 0 (sem relogio) ou clampado em 10..7200."""
    number = _safe_int(value, _TIME_SENTINEL)
    if number == _TIME_SENTINEL:
        number = _safe_int(default, 0)
    if number == 0:
        return 0
    return max(GAME_TIME_INITIAL_MIN_SECONDS,
               min(GAME_TIME_INITIAL_MAX_SECONDS, number))

def _clamp_time_increment(value, default=0) -> int:
    """time_increment saneado: clampado em 0..60."""
    number = _safe_int(value, _TIME_SENTINEL)
    if number == _TIME_SENTINEL:
        number = _safe_int(default, 0)
    return max(0, min(GAME_TIME_INCREMENT_MAX_SECONDS, number))

def _repair_future_last_move(conn, game_id, raw_last_move_time, now=None):
    """Beta 118: last_move_time muito no futuro e reparado para agora.

    Sem reparo, o elapsed ficava 0 para sempre: timeout e auto-abort do
    primeiro lance nunca liquidavam e quem devia mover ganhava tempo
    infinito. O UPDATE e guardado pelo valor cru lido (corrida com um
    lance real nao casa e nada muda); devolve o novo instante ou None.
    Ninguem perde tempo: o relogio recomeca a contar de agora.
    """
    now = time.time() if now is None else now
    value = raw_last_move_time
    if isinstance(value, (bytes, bytearray, memoryview)):
        value = _as_text(value)
    # Beta 121: lixo/NULL/<=0/bool tambem repara como o futuro — antes
    # o relogio congelava (elapsed 0) ou a bandeira nunca caia. So
    # partida 'active' entra aqui (guarda no UPDATE); 'waiting' com
    # NULL legitimo nao e tocada. Ninguem perde tempo: conta de agora.
    if isinstance(value, bool) or value is None:
        epoch = 0.0
    else:
        epoch = _safe_float(value, 0.0)
    if 0 < epoch <= now + _LAST_MOVE_FUTURE_SKEW:
        return None
    claimed = conn.execute(
        "UPDATE games SET last_move_time = ?, updated_at = CURRENT_TIMESTAMP "
        "WHERE CAST(id AS TEXT) = ? AND CAST(status AS TEXT) = 'active' "
        "AND COALESCE(last_move_time, -1) = COALESCE(?, -1)",
        (now, game_id, raw_last_move_time))
    # Beta 121: gemeas TEXT+BLOB dao rowcount>1 e a escrita vale.
    return now if claimed.rowcount >= 1 else None


@game_bp.before_request
def validate_game_path_id():
    view_args = request.view_args or {}
    game_id = view_args.get('game_id')
    if game_id is not None and re.fullmatch(r'[A-Za-z0-9_-]{1,64}', game_id) is None:
        return jsonify({"error": "ID de partida inválido."}), 400

def _guest_username() -> str:
    """Identidade de convidado presa ao cookie assinado, não a um nome digitado."""
    guest = session.get('guest_username')
    if not isinstance(guest, str) or not re.fullmatch(r'Convidado_[A-Za-z0-9_-]{12,32}', guest):
        guest = f"Convidado_{secrets.token_urlsafe(GAME_GUEST_NAME_TOKEN_BYTES)}"
        session['guest_username'] = guest
        session.permanent = True
    return guest


def resolve_game_actor(conn=None, game_id=None, row=None) -> str | None:
    """Ator da partida, so da sessao/cookie assinado (Beta 134).

    Beta 135 (500#154, parte jogo): quem criou partida contra bot como
    convidado e depois entrou numa conta (sem ser participante dela)
    perdia a propria partida — a conta logada mascarava o convidado
    do cookie. Com a partida em maos (row ou conn+game_id): conta
    logada NAO participante + guest_username da sessao participante
    + game_type='bot' (sem classic_mode/Bermuda) => ator e o
    convidado. PvP/Bermuda nunca: la o convidado nao transfere dono
    nem joga pela conta. Sem contexto de partida, comportamento
    antigo (conta logada manda; senao convidado do cookie).
    """
    authenticated_username = session.get('username')
    guest = session.get('guest_username')
    if not (isinstance(guest, str)
            and re.fullmatch(r'Convidado_[A-Za-z0-9_-]{12,32}', guest)):
        guest = None
    if authenticated_username:
        if guest and (row is not None or (conn is not None and game_id)):
            game_row = row
            if game_row is None:
                game_row = conn.execute(
                    "SELECT white_user, black_user, game_type, classic_mode "
                    "FROM games WHERE CAST(id AS TEXT) = ?", (game_id,)).fetchone()
            if game_row is not None:
                _players = (_as_text(game_row['white_user']),
                            _as_text(game_row['black_user']))
                # Beta 168 (300#51): classic_mode e garantida pelo schema
                # (CREATE + migracao em core/db.py) e selecionada em toda
                # consulta que alimenta esta funcao; sem checagem de coluna.
                _classic = _as_text(game_row['classic_mode'])
                if (authenticated_username not in _players
                        and guest in _players
                        and _as_text(game_row['game_type']) == 'bot'
                        and not _classic):
                    return guest
        return authenticated_username
    # O nome enviado pelo cliente é ignorado: só o cookie prova o convidado.
    return guest


# Beta 138 (500#205): cache curto do historico normalizado por texto
# cru — o /state normalizava o mesmo JSON varias vezes na mesma
# requisicao (e a cada poll). Copia rasa por chamada: quem muta a
# lista/dicts devolvidos nao envenena o cache. Teto pequeno e so
# historico de tamanho comum entra (gigante nao fica residente).
_NORMALIZED_HISTORY_CACHE = {}
_NORMALIZED_HISTORY_CACHE_LOCK = threading.Lock()
_NORMALIZED_HISTORY_CACHE_MAX = 32


def _normalize_history(raw) -> list[dict]:
    """Beta 72: histórico gravado corrompido não pode virar 500.

    Aceita o JSON do banco (ou lista já parseada) e devolve sempre
    list[dict]: JSON inválido, tipo errado (dict/str/número no lugar da
    lista) e itens que não são dict viram []/são descartados; campos
    uci/san/turn não-string viram '' e relógios não numéricos somem.
    Quem precisa do histórico íntegro (repetição) continua detectando a
    divergência pelo FEN via _safe_board/board_from_game_state.
    """
    _cache_key = None
    if isinstance(raw, str) and 0 < len(raw) <= GAME_HISTORY_RAW_MAX_CHARS:
        _cache_key = raw
        with _NORMALIZED_HISTORY_CACHE_LOCK:
            _cached = _NORMALIZED_HISTORY_CACHE.get(_cache_key)
        if _cached is not None:
            return [dict(entry) for entry in _cached]
    if isinstance(raw, (str, bytes)):
        try:
            raw = json.loads(raw or '[]')
        except (TypeError, ValueError):
            return []
    if not isinstance(raw, list):
        return []
    normalized = []
    # Beta 77: histórico gigante/corrompido não pode virar resposta JSON
    # inválida (NaN/Infinity) nem payload sem teto. Só os campos que o
    # cliente usa sobrevivem, com tamanhos e relógios saneados.
    for item in raw[:GAME_HISTORY_MAX_ITEMS]:
        if not isinstance(item, dict):
            continue
        entry = {}
        for field, limit in (('uci', GAME_HISTORY_UCI_MAX_CHARS),
                             ('san', GAME_HISTORY_SAN_MAX_CHARS),
                             ('turn', GAME_HISTORY_TURN_MAX_CHARS)):
            if field in item:
                entry[field] = item[field][:limit] if isinstance(item[field], str) else ''
        for field in ('white_time', 'black_time'):
            value = item.get(field)
            if isinstance(value, (int, float)) and not isinstance(value, bool):
                # Beta 82: inteiro gigante no JSON gravado estoura
                # OverflowError no float() (mesma classe da Beta 81 no
                # _safe_float) — relógio podre só some do item, sem 500.
                try:
                    number = float(value)
                except (TypeError, ValueError, OverflowError):  # Beta 82
                    continue
                if number == number and abs(number) != float('inf'):
                    entry[field] = round(
                        max(0.0, min(number, _CLOCK_CAP_SECONDS)),
                        GAME_HISTORY_CLOCK_DECIMALS)
        normalized.append(entry)
    if _cache_key is not None and len(normalized) <= GAME_HISTORY_CACHE_STORE_MAX_ITEMS:
        with _NORMALIZED_HISTORY_CACHE_LOCK:
            if len(_NORMALIZED_HISTORY_CACHE) >= _NORMALIZED_HISTORY_CACHE_MAX:
                _NORMALIZED_HISTORY_CACHE.pop(
                    next(iter(_NORMALIZED_HISTORY_CACHE)), None)
            _NORMALIZED_HISTORY_CACHE[_cache_key] = [
                dict(entry) for entry in normalized]
    return normalized


def _history_is_corrupt(raw) -> bool:
    """Beta 121: historico gravado ilegivel (JSON lixo, nao-lista, item
    sem UCI valido) e registro corrompido — replay/analise respondem
    422 claro em vez de 200 vazio ou 503. Lista vazia e legitima."""
    if isinstance(raw, (bytes, bytearray, memoryview)):
        raw = _as_text(raw)
    if isinstance(raw, str):
        if not raw.strip():
            return False
        try:
            raw = json.loads(raw)
        except (TypeError, ValueError):
            return True
    if raw is None:
        return False
    if not isinstance(raw, list):
        return True
    return any(not isinstance(item, dict) or not has_uci_format(item.get('uci') or '')
               for item in raw)


def _valid_plies(history) -> int:
    # Beta 117: dict vazio/sem UCI no historico corrompido nao e lance;
    # o anti-farm contava len(history) e [{}]*10 pagava moedas/selo.
    return sum(1 for item in history or []
               if isinstance(item, dict) and has_uci_format(item.get('uci') or ''))


def _history_replays_to_fen(history, fen) -> bool:
    """Beta 135 (500#133): historico legal que chega no FEN gravado.
    Beta 349: implementacao unica em core/seals.py (a mesma que
    decide vitoria limpa de selo); moedas/missoes seguem chamando
    daqui com o mesmo resultado."""
    return _seal_history_replays_to_fen(history, fen)


def _fen_plies(fen) -> int:
    """Meios-lances derivados do FEN (numero do lance + vez).

    Beta 121: FEN avancado com historico vazio/corrompido nao pode
    fingir que ninguem moveu (abort/first-move escapavam). FEN invalido
    devolve 0 e quem chama decide pelo historico valido.
    """
    text = _as_text(fen)
    if not has_valid_fen(text):
        return 0
    parts = text.split(' ')
    try:
        fullmove = int(parts[5])
    except (IndexError, ValueError):
        return 0
    if fullmove < 1:
        return 0
    return (fullmove - 1) * 2 + (1 if parts[1] == 'b' else 0)


def _player_has_moved(history, turn_letter, fen=None) -> bool:
    """Beta 116: o lado já moveu, mesmo em histórico legado sem 'turn'.

    A Beta 115 corrigiu a paridade só no first_move; abort e
    player_has_moved ainda liam só o campo 'turn' e tratavam quem já
    moveu como se não tivesse movido. A paridade do índice decide o
    legado (1+ meio-lance = brancas moveram; 2+ = pretas também) e o
    campo explícito continua valendo quando presente.
    """
    if turn_letter not in ('w', 'b'):
        return False
    # Beta 121: so lance com UCI valido conta — dict vazio/sem UCI nao
    # trava abort legitimo nem prova que o lado moveu; e o FEN avancado
    # prova movimento mesmo com historico vazio.
    valid = [item for item in history or []
             if isinstance(item, dict) and has_uci_format(item.get('uci') or '')]
    if any(item.get('turn') == turn_letter for item in valid):
        return True
    plies = max(len(valid), _fen_plies(fen))
    return plies >= (1 if turn_letter == 'w' else 2)


def _history_signature(history) -> str:
    """Beta 115: assinatura do histórico para o poll do /state.

    Até a Beta 114 o history_unchanged comparava só o TAMANHO: um
    histórico local divergente com o mesmo número de lances (troca de
    partida, volta-lance refeito com outro lance, estado local
    corrompido) era dado como igual e nunca era corrigido. Agora o
    cliente manda também esta assinatura (FNV-1a 32 bits sobre
    uci,san,turn de cada lance, UTF-8 — mesmo cálculo no JS) e o
    servidor só omite o histórico quando tamanho E assinatura batem.
    Cliente antigo sem assinatura recebe o histórico integral (seguro).
    """
    value = GAME_HISTORY_SIGNATURE_FNV_OFFSET_BASIS  # Beta 210 (300#100): base nomeada, mesmo valor
    for entry in history or []:
        if not isinstance(entry, dict):
            entry = {}
        text = '{},{},{};'.format(
            entry.get('uci') or '', entry.get('san') or '',
            entry.get('turn') or '')
        for byte in text.encode('utf-8', 'replace'):
            value ^= byte
            value = (value * GAME_HISTORY_SIGNATURE_FNV_PRIME) & GAME_HISTORY_SIGNATURE_MASK_32  # Beta 210 (300#100): primo/mascara nomeados, mesmos valores
    return format(value, '08x')


_bot_move_signature_cache = {}
# Beta 135 (500#104): cache curto da dica repetida na mesma posicao
# (game_id, fen, bot_rating) -> (expira_monotonic, move_uci, think_ms).
# Dica e deterministica o bastante p/ reusar por segundos; teto com
# expurgo de expirados/mais antigos p/ nao crescer sem limite.
_hint_cache = {}
_hint_cache_lock = threading.Lock()
_HINT_CACHE_TTL_SECONDS = 15.0
_HINT_CACHE_MAX = 128
_bot_thinking_leases = {}
_bot_thinking_leases_lock = threading.Lock()
# Beta 145 (500#171): backoff do resgate do bot. Se o motor falha ou
# devolve lance inválido, last_move_time não muda e cada poll do
# /state (de qualquer espectador) chamava o motor de novo na hora,
# queimando slot/fila enquanto o motor estivesse ocupado ou caído.
# game_id -> (tentativas seguidas, próximo resgate em monotonic).
# Sucesso limpa a entrada; teto de entradas com expurgo dos vencidos.
_bot_rescue_backoff = {}
_bot_rescue_backoff_lock = threading.Lock()
_BOT_RESCUE_BACKOFF_BASE_SECONDS = 1.0  # Beta 298: resgate nao pode custar meio minuto
_BOT_RESCUE_BACKOFF_MAX_SECONDS = 6.0  # Beta 298
_BOT_RESCUE_BACKOFF_LOW_CLOCK_MAX_SECONDS = 1.0  # Beta 298
_BOT_RESCUE_BACKOFF_MAX_ENTRIES = 512


def _bot_rescue_allowed(game_id, now=None):
    """True se o backoff do resgate já venceu (ou não existe)."""
    if not game_id:
        return True
    now = time.monotonic() if now is None else now
    with _bot_rescue_backoff_lock:
        entry = _bot_rescue_backoff.get(str(game_id))
        if entry is None:
            return True
        if entry[1] <= now:
            # Vencido: mantém as tentativas (a próxima falha dobra o
            # atraso) mas libera esta tentativa.
            return True
        return False


def _bot_rescue_failed(game_id, low_clock=False, now=None):
    """Agenda o próximo resgate com atraso dobrando (3, 6, 12...).

    Com o relógio do bot baixo o teto é 2 s (mesmo limiar do resgate
    rápido), para o backoff não custar a bandeira.
    """
    if not game_id:
        return
    now = time.monotonic() if now is None else now
    cap = (_BOT_RESCUE_BACKOFF_LOW_CLOCK_MAX_SECONDS if low_clock
           else _BOT_RESCUE_BACKOFF_MAX_SECONDS)
    with _bot_rescue_backoff_lock:
        # Expurgo: entradas vencidas há muito tempo saem; acima do
        # teto saem as de próximo resgate mais antigo.
        stale = [key for key, value in _bot_rescue_backoff.items()
                 if value[1] < now - _BOT_RESCUE_BACKOFF_MAX_SECONDS]
        for key in stale:
            _bot_rescue_backoff.pop(key, None)
        attempts = _bot_rescue_backoff.get(str(game_id), (0, 0.0))[0] + 1
        delay = min(cap, _BOT_RESCUE_BACKOFF_BASE_SECONDS * (2 ** (attempts - 1)))
        _bot_rescue_backoff[str(game_id)] = (attempts, now + delay)
        excess = len(_bot_rescue_backoff) - _BOT_RESCUE_BACKOFF_MAX_ENTRIES
        if excess > 0:
            for key, _value in sorted(
                    _bot_rescue_backoff.items(),
                    key=lambda item: item[1][1])[:excess]:
                _bot_rescue_backoff.pop(key, None)


def _bot_rescue_succeeded(game_id):
    """Resgate que moveu limpa o backoff da partida."""
    if not game_id:
        return
    with _bot_rescue_backoff_lock:
        _bot_rescue_backoff.pop(str(game_id), None)


def _bot_rescue_attempts(game_id):
    """Beta 298: falhas seguidas do resgate (p/ fallback nao travar)."""
    with _bot_rescue_backoff_lock:
        return _bot_rescue_backoff.get(str(game_id), (0, 0.0))[0]


def _fallback_bot_move(board):
    """Beta 298: lance legal de emergencia quando o motor falha de
    forma repetida. Nao e aleatorio uniforme: mate > promocao >
    captura boa (MVV-LVA) > xeque > centro. So entra apos falhas
    repetidas do resgate -- partida travada e pior que lance fraco,
    e o relogio do jogador nao pode pagar pane do servidor."""
    legal = list(board.legal_moves)
    if not legal:
        return None
    values = {chess.PAWN: 100, chess.KNIGHT: 320, chess.BISHOP: 330,
              chess.ROOK: 500, chess.QUEEN: 900, chess.KING: 0}
    best, best_score = None, None
    for move in legal:
        score = 0
        captured = board.piece_at(move.to_square)
        if captured:
            score += 10 * values.get(captured.piece_type, 0)
            attacker = board.piece_at(move.from_square)
            if attacker:
                score -= values.get(attacker.piece_type, 0) // 10
        if move.promotion:
            score += values.get(move.promotion, 0)
        # Centro: casas d4/e4/d5/e5 valem mais que borda.
        score += 12 - (abs(3.5 - chess.square_file(move.to_square))
                       + abs(3.5 - chess.square_rank(move.to_square))) * 2
        board.push(move)
        if board.is_checkmate():
            score += 100000
        elif board.is_check():
            score += 60
        if board.is_stalemate() or board.is_insufficient_material():
            score -= 5000
        board.pop()
        if best_score is None or score > best_score:
            best, best_score = move, score
    return best.uci() if best else None


_BOT_THINKING_LEASES_MAX = 512
# Beta 137 (500#170): TTL da lease e teto total de renovação. O
# cálculo nominal cabe em ~7 s (espera de slot 2 s + timeout do
# motor 4,5 s, com o sono de pensamento dentro desse total), mas
# criar motor novo tenta cada candidato com timeout próprio e um
# servidor carregado pode passar dos 20 s: sem renovar, a lease
# expirava com o motor ainda trabalhando e o resgate duplicava o
# cálculo. A renovação tem teto para cálculo morto não travar a
# partida para sempre — depois dele a lease expira e o resgate
# volta a ser possível (as guardas de banco barram lance duplicado).
_BOT_THINKING_LEASE_TTL_SECONDS = 20.0
_BOT_THINKING_LEASE_MAX_RENEW_SECONDS = 90.0
# Beta 196 (MELHORIAS_300 #100, parcial): faixa valida do TTL da
# lease numa fonte so, com os MESMOS valores de antes. TTL pedido
# abaixo de 1 s vira 1 s (lease nao nasce vencida) e acima de
# 120 s vira 120 s (nenhum chamador segura a partida alem disso).
GAME_BOT_THINKING_LEASE_TTL_MIN_SECONDS = 1.0  # piso do TTL da lease do bot
GAME_BOT_THINKING_LEASE_TTL_MAX_SECONDS = 120.0  # teto do TTL da lease do bot


def _purge_bot_thinking_leases(now, limit=None):
    """Beta 116: expurga leases expiradas (sob a trava do chamador).

    Sem expurgo, cada partida que já pensou uma vez deixava uma entrada
    eterna no dict (crescimento sem teto no processo). Acima do teto,
    saem as de expiração mais antiga: perder uma lease só permite uma
    chamada duplicada ao motor, que as guardas de banco já barram.
    """
    # Beta 117: lease guarda (expiracao, token) — release do dono antigo
    # nao apaga a lease do novo dono apos expirar e ser retomada.
    def _lease_expires(value):
        return value[0] if isinstance(value, tuple) else value
    expired = [key for key, value in _bot_thinking_leases.items() if _lease_expires(value) <= now]
    for key in expired:
        _bot_thinking_leases.pop(key, None)
    excess = len(_bot_thinking_leases) - (_BOT_THINKING_LEASES_MAX if limit is None else limit)
    if excess > 0:
        for key, _expires in sorted(_bot_thinking_leases.items(), key=lambda item: _lease_expires(item[1]))[:excess]:
            _bot_thinking_leases.pop(key, None)


def _claim_bot_thinking(game_id, ttl_seconds=_BOT_THINKING_LEASE_TTL_SECONDS):
    """Beta 77: uma única chamada ao motor por partida neste processo.

    O /move original e o resgate do /state podiam pensar ao mesmo tempo
    (duplicando CPU e disputando slots); as guardas de banco já evitavam
    lance duplicado, mas não o desperdício. A lease expira sozinha para
    uma chamada morta não travar a partida para sempre.
    """
    if not game_id:
        # Beta 120 (#48): sem game_id não há lease possível — fail-closed
        # (False, como lease ocupada) em vez do token truthy 'sem-lease',
        # que deixava qualquer chamador pensar sem exclusão nenhuma.
        # Chamadores conferidos: /state só pensa se o token for truthy e
        # o /move devolve 503 se for falsy; _release_bot_thinking('') já
        # é no-op. Sem migração para banco: workers=1 por desenho.
        return False
    # Beta 137 (500#170): TTL corrompido (NaN/infinito/negativo) não
    # vira lease eterna nem expirada ao nascer.
    try:
        ttl_seconds = float(ttl_seconds)
    except (TypeError, ValueError, OverflowError):
        ttl_seconds = _BOT_THINKING_LEASE_TTL_SECONDS
    if ttl_seconds != ttl_seconds or ttl_seconds in (
            float('inf'), float('-inf')):
        ttl_seconds = _BOT_THINKING_LEASE_TTL_SECONDS
    ttl_seconds = max(GAME_BOT_THINKING_LEASE_TTL_MIN_SECONDS,
                      min(ttl_seconds,
                          GAME_BOT_THINKING_LEASE_TTL_MAX_SECONDS))
    now = time.monotonic()
    with _bot_thinking_leases_lock:
        # Beta 116: sem crescimento eterno (teto ja conta a nova lease)
        _purge_bot_thinking_leases(now, limit=_BOT_THINKING_LEASES_MAX - 1)
        _lease = _bot_thinking_leases.get(str(game_id), (0.0, None))
        expires = _lease[0] if isinstance(_lease, tuple) else _lease
        if expires > now:
            return False
        token = secrets.token_hex(GAME_BOT_LEASE_TOKEN_BYTES)  # Beta 117 (#48): dono da lease; Beta 209 (300#100): tamanho nomeado
        _bot_thinking_leases[str(game_id)] = (now + ttl_seconds, token)
        return token


def _release_bot_thinking(game_id, token):
    # Beta 129 (500#169): token obrigatorio — sem ele, qualquer chamador
    # futuro derrubava a lease alheia e dois motores pensavam juntos.
    if not game_id or not token:
        return
    with _bot_thinking_leases_lock:
        current = _bot_thinking_leases.get(str(game_id))
        if current is not None and current[1] == token:
            _bot_thinking_leases.pop(str(game_id), None)


def _renew_bot_thinking(game_id, token,
                        ttl_seconds=_BOT_THINKING_LEASE_TTL_SECONDS):
    """Beta 137 (500#170): estende a lease do dono atual.

    Só renova se o token ainda for o dono: se a lease expirou e
    outro cálculo assumiu, o dono antigo não rouba a lease de volta
    (devolve False e o heartbeat para). Expirada sem novo dono,
    revive — é o mesmo cálculo ainda trabalhando.
    """
    if not game_id or not token:
        return False
    now = time.monotonic()
    with _bot_thinking_leases_lock:
        current = _bot_thinking_leases.get(str(game_id))
        if current is None or current[1] != token:
            return False
        _bot_thinking_leases[str(game_id)] = (now + ttl_seconds, token)
        return True


def _bot_lease_heartbeat(game_id, token):
    """Beta 137 (500#170): renova a lease enquanto o motor calcula.

    Devolve um ``threading.Event``; quem chamou sinaliza o evento ao
    fim do cálculo e a thread encerra. Sem lease (token falsy) não
    cria thread. Renova a cada quarto do TTL e para no teto total:
    cálculo travado para sempre não segura a partida para sempre.
    """
    stop = threading.Event()
    if not game_id or not token:
        return stop
    interval = (_BOT_THINKING_LEASE_TTL_SECONDS
                / GAME_BOT_THINKING_LEASE_RENEW_DIVISOR)
    deadline = time.monotonic() + _BOT_THINKING_LEASE_MAX_RENEW_SECONDS

    def _beat():
        while not stop.wait(interval):
            if time.monotonic() >= deadline:
                return
            if not _renew_bot_thinking(game_id, token):
                return

    thread = threading.Thread(
        target=_beat, name=f"bot-lease-{game_id}", daemon=True)
    thread.start()
    return stop


def _bot_thinking_active(game_id):
    if not game_id:
        return False
    now = time.monotonic()
    with _bot_thinking_leases_lock:
        _purge_bot_thinking_leases(now)  # Beta 116: poll tambem expurga
        return _bot_thinking_leases.get(str(game_id), (0.0, None))[0] > now


def _engine_global_budget_response(cost):
    """Beta 289 (500#204): None se o orcamento global do motor paga
    ``cost``; senao a resposta 429 pronta (mensagem ja traduzida do
    rate limit + Retry-After real). So calculo novo chama isto:
    acerto de cache nao consome orcamento de ninguem."""
    allowed, retry_after = consume_global_budget(
        'engine-optional', cost, GAME_ENGINE_GLOBAL_BUDGET_UNITS,
        GAME_RATE_WINDOW_SECONDS)
    if allowed:
        return None
    response = jsonify({
        "error": "Muitas requisições em curto intervalo. Aguarde alguns instantes."})
    response.headers['Retry-After'] = str(retry_after)
    return response, 429


def _bot_clock_elapsed(started_at, think_ms):
    """Tempo que sai do relogio do bot: o pensamento INTEIRO.

    Beta 294 (relato do Gabriel, 10+5): o desconto ignorava o
    ``think_ms`` e tinha teto de 10 s na parede (resgate: 5 s) --
    pensou 10 s, o relogio descia ate 9:50 na tela e saltava pra
    10:05 (so o incremento), em vez de 10:00 - 0:10 + 0:05 = 9:55.
    Agora desconta o MAIOR entre o tempo de parede decorrido e o
    tempo de pensamento do motor, sem teto: relogio novo =
    anterior - pensado + incremento, em qualquer ritmo.
    """
    try:
        thought_ms = float(think_ms)
    except (TypeError, ValueError, OverflowError):
        thought_ms = 0.0
    if thought_ms != thought_ms or thought_ms in (float('inf'), float('-inf')):
        thought_ms = 0.0
    thought_ms = min(max(0.0, thought_ms), GAME_BOT_THINK_MAX_MS)
    return max(max(0.0, time.time() - started_at),
               thought_ms / GAME_MS_PER_SECOND)


def _validated_bot_result(board, result):
    """Beta 77: resultado do motor nunca entra sem validação.

    UCI inválido virava 500 e UCI ilegal era gravado como lance (o
    python-chess aceita push pseudo-legal sem conferir legalidade).
    Agora qualquer resultado fora do contrato vira RuntimeError, que os
    chamadores já tratam como motor indisponível (503/adiar/fallback).
    """
    if not isinstance(result, (tuple, list)) or len(result) != 2:
        raise RuntimeError('Motor retornou resultado inválido.')
    bot_uci, think_ms = result
    try:
        think_ms = int(float(think_ms))
    except (TypeError, ValueError, OverflowError):
        think_ms = 0
    think_ms = max(0, min(think_ms, GAME_BOT_THINK_MAX_MS))
    if bot_uci is None:
        if board.is_game_over():
            return None, think_ms
        raise RuntimeError('Motor não retornou lance.')
    if not isinstance(bot_uci, str):
        raise RuntimeError('Motor retornou lance inválido.')
    bot_uci = bot_uci.strip().lower()
    if not has_uci_format(bot_uci):
        raise RuntimeError('Motor retornou lance inválido.')
    try:
        bot_obj = chess.Move.from_uci(bot_uci)
    except (TypeError, ValueError):
        raise RuntimeError('Motor retornou lance inválido.') from None
    if not board.is_legal(bot_obj):  # Beta 136 (500#193): sem gerar todos os legais
        raise RuntimeError('Motor retornou lance ilegal.')
    return bot_uci, think_ms


def _bot_move_strict(board, bot_rating, remaining_time=None, min_think_seconds=None,
                     lease_game_id=None, lease_token=None):
    """Beta 72/77: lance do bot sem inventar lance aleatório se o motor
    estiver ocupado (EngineBusyError -> chamador responde 503 / adia).

    A inspeção de assinatura mantém compatibilidade com substitutos de
    get_bot_move_fide sem os parâmetros novos e fica em cache por função
    (não repetir inspect a cada lance). O resultado é validado contra a
    posição antes de qualquer chamador gravar.
    """
    import inspect
    fn = get_bot_move_fide
    # Beta 136 (300#47): cache chaveado pela FUNCAO (id() reusado de
    # funcao morta entregava assinatura alheia) e remaining_time so
    # vai se a funcao aceita (substituto antigo quebrava TypeError).
    params = _bot_move_signature_cache.get(fn)
    if params is None:
        params = inspect.signature(fn).parameters
        if len(_bot_move_signature_cache) > GAME_BOT_SIGNATURE_CACHE_MAX:
            _bot_move_signature_cache.clear()
        _bot_move_signature_cache[fn] = params
    accepts_kwargs = any(param.kind == inspect.Parameter.VAR_KEYWORD for param in params.values())
    kwargs = {}
    if 'remaining_time' in params or accepts_kwargs:
        kwargs['remaining_time'] = remaining_time
    if 'raise_on_busy' in params or accepts_kwargs:
        kwargs['raise_on_busy'] = True
    if min_think_seconds is not None and ('min_think_seconds' in params or accepts_kwargs):
        kwargs['min_think_seconds'] = min_think_seconds
    # Beta 137 (500#170): quem detém a lease passa o token e ela é
    # renovada durante todo o cálculo (não só no claim), mesmo se o
    # motor demorar além do TTL. O heartbeat para em qualquer saída,
    # inclusive exceção do motor.
    heartbeat_stop = _bot_lease_heartbeat(lease_game_id, lease_token)
    try:
        result = fn(board, bot_rating, **kwargs)
    finally:
        heartbeat_stop.set()
    return _validated_bot_result(board, result)


def _engine_unavailable(exc):
    # Beta 290: distingue motor ausente/falhando (bot fraco pode
    # jogar lance legal) de UCI invalido/ilegal (nunca aleatorio,
    # Beta 77/132: 503 com lance do jogador gravado).
    msg = str(exc)
    return ('Stockfish indisponivel' in msg
            or 'Não foi possível iniciar Stockfish' in msg
            or 'Stockfish falhou ao calcular' in msg)


def _move_payload_from_row(row, time_initial=0):
    """Beta 77: estado verdadeiro completo para reenvio/mudança no meio.

    Antes essas respostas traziam bot_move=None, draw_claimable=False e
    omitiam empate/takeback, apagando na tela o que o servidor já sabia.
    """
    history = _normalize_history(row['history'])
    status = _as_text(row['status'])  # Beta 102: status em BLOB não casava 'active'/'waiting'
    # Beta 121: vez efetiva (FEN valido manda) tambem no payload.
    turn = _effective_turn(row) or _as_text(row['turn'])
    time_initial = _clamp_time_initial(time_initial)  # Beta 121: ritmo clampado
    # Beta 121: em partida ativa, relogio texto/NULL nao ressuscita o
    # relogio cheio (default era time_initial); default 0, fail-closed.
    _clock_default = 0 if status == 'active' else time_initial
    bot_move = None
    if history:
        last = history[-1]
        last_user = _as_text(row['white_user']) if last.get('turn') == 'w' else _as_text(row['black_user']) if last.get('turn') == 'b' else ''  # Beta 102
        if str(last_user).startswith('Bot:') and last.get('uci'):
            bot_move = {'uci': last.get('uci'), 'san': last.get('san')}
    draw_reason = None
    if status == 'active' and len(history) >= GAME_CLAIMABLE_DRAW_MIN_PLIES:
        board = _safe_board(row['fen'], history)
        if board is not None:
            claim = claimable_draw_reason(board)
            draw_reason = claim[1] if claim else None
    bot_turn = (turn == 'w' and _as_text(row['white_user']).startswith('Bot:')) or (
        turn == 'b' and _as_text(row['black_user']).startswith('Bot:'))
    # Beta 295: relogio VIVO no payload (gravado menos o decorrido
    # do lado da vez, pelo timestamp do servidor). Antes o retry
    # devolvia o relogio gravado e a tela ressuscitava o tempo de
    # quem estava pensando (fora do app, parecia que parou).
    _live_white = _capped_clock(row['white_time'], _clock_default)
    _live_black = _capped_clock(row['black_time'], _clock_default)
    if status == 'active' and time_initial > 0 and turn in ('w', 'b'):
        _elapsed = max(0.0, time.time() - _epoch_seconds(
            row['last_move_time'], time.time()))
        if bot_turn:
            # Beta 298: ausencia longa nao zera o relogio do bot no
            # payload (resgate joga; bandeira do bot nao liquida so
            # pela ausencia do jogador). Beta 346: piso de exibicao
            # -- nunca 0:00 com a partida ativa na vez do bot.
            _elapsed = min(_elapsed, 12.0)
            _floor = BOT_CLOCK_DISPLAY_FLOOR_SECONDS
            if turn == 'w':
                _live_white = max(_floor if _live_white > 0 else 0.0,
                                  _live_white - _elapsed)
            else:
                _live_black = max(_floor if _live_black > 0 else 0.0,
                                  _live_black - _elapsed)
        elif turn == 'w':
            _live_white = max(0.0, _live_white - _elapsed)
        else:
            _live_black = max(0.0, _live_black - _elapsed)
    return {
        'success': True,
        # Beta 93: campos de texto em BLOB decodificam (jsonify quebrava com 500).
        'fen': _as_text(row['fen']),
        'history': history,
        'turn': _as_text(turn),
        'white_time': _bot_display_clock(
            _live_white, _as_text(row['white_user']).startswith('Bot:')),
        'black_time': _bot_display_clock(
            _live_black, _as_text(row['black_user']).startswith('Bot:')),
        'status': _as_text(status),
        'winner': _as_text(row['winner']) or None,
        'termination_reason': _as_text(row['termination_reason']) or None,
        'bot_move': bot_move,
        'bot_pending': bool(status == 'active' and bot_turn),
        'server_time': time.time(),  # Beta 298: carimbo p/ cliente ignorar estado velho
        'game_over': status != 'active',
        'draw_claimable': bool(draw_reason),
        'draw_claim_reason': draw_reason,
        # Beta 168 (300#51): colunas garantidas pelo schema e presentes
        # em _GAME_ROW_COLUMNS, unica fonte das linhas deste payload.
        'draw_offered_by': _as_text(row['draw_offered_by']) or None,
        'takeback_requested_by': _as_text(row['takeback_requested_by']) or None,
        'earned_coins': 0,
        'missions_completed': [],
        'rating_change': 0,
        'new_rating': None,
        'classic_rating_change': 0,
    }


def _timeout_move_payload(*, fen, history, turn, white_time, black_time,
                          white_user, black_user, status, winner, reason,
                          earned_coins=0, missions_completed=(),
                          rating_change=0, new_rating=None,
                          classic_rating_change=0):
    """Beta 348 (QA-A1): timeout liquidado no /move devolve o estado
    completo, igual ao lance normal. Antes voltava so
    {error, game_over, status, winner, earned_coins...} sem success/
    fen/relogios: o front caia no ramo de lance rejeitado, mostrava o
    timeout como aviso de ilegal e a folha de fim perdia as moedas
    creditadas. error segue no payload p/ cliente antigo; success
    True + fen/historico/relogios finais (0 no lado que caiu) fazem
    o front aplicar o fim direto, com earned_coins."""
    return {
        'success': True,
        'error': reason,
        'fen': fen,
        'history': history,
        'turn': turn,
        'white_time': _bot_display_clock(
            white_time, str(white_user).startswith('Bot:')),
        'black_time': _bot_display_clock(
            black_time, str(black_user).startswith('Bot:')),
        'status': status,
        'winner': winner or None,
        'termination_reason': reason or None,
        'bot_move': None,
        'bot_pending': False,
        'server_time': time.time(),
        'game_over': True,
        'draw_claimable': False,
        'draw_claim_reason': None,
        'draw_offered_by': None,
        'takeback_requested_by': None,
        'earned_coins': earned_coins,
        'missions_completed': list(missions_completed),
        'rating_change': rating_change,
        'new_rating': new_rating,
        'classic_rating_change': classic_rating_change,
    }


# Beta 189 (300#100): teto de seguranca do premio por partida/jogador
# em fonte unica; valor igual ao literal antigo (100000).
GAME_COIN_AWARD_MAX_AMOUNT = 100000


def award_game_coins(conn, game_id: str, username: str, amount: int) -> int:
    """Paga moedas uma única vez por partida/jogador, em qualquer tipo de fim."""
    # Beta 116: game_id/username explícitos e saneados; sem partida
    # identificada não há idempotência possível, então não paga
    # (fail-closed). A checagem restored/assisted usa ESTA partida,
    # não a da rota ambiente (fora de rota ela pagava restaurada).
    game_id = _as_text(game_id)
    username = _as_text(username)
    # Beta 122: amount nao-int (str/float/bool) estourava TypeError ou
    # pagava truncado; e partida inexistente pagava moeda fantasma
    # (helper direto sem linha em games). Fail-closed nos dois.
    if isinstance(amount, bool) or not isinstance(amount, int) or amount <= 0 or amount > GAME_COIN_AWARD_MAX_AMOUNT:
        return 0
    if not game_id or not username or username.startswith(('Bot:', 'Convidado_')):
        return 0
    # Beta 123: quem nao jogou a partida nao recebe moeda dela
    # (helper direto pagava qualquer conta existente; reproduzido:
    # espectadora ganhou 50 de partida alheia). Participante e a
    # linha da partida, nao o argumento do chamador.
    _game_row = conn.execute(
        "SELECT white_user, black_user FROM games WHERE CAST(id AS TEXT) = ?",
        (game_id,)).fetchone()
    if not _game_row or username not in (_as_text(_game_row['white_user']),
                                         _as_text(_game_row['black_user'])):
        return 0
    if _current_game_is_restored(conn, game_id):
        return 0
    # Beta 116: linha prévia em BLOB não casava a PK no INSERT OR
    # IGNORE e as moedas pagavam de novo. CAST reconhece a prévia.
    if conn.execute(
        "SELECT 1 FROM game_coin_awards WHERE CAST(game_id AS TEXT) = ? AND CAST(username AS TEXT) = ? LIMIT 1",
        (game_id, username)).fetchone():
        return 0
    inserted = conn.execute(
        "INSERT OR IGNORE INTO game_coin_awards (game_id, username, amount) VALUES (?, ?, ?)",
        (game_id, username, int(amount))
    )
    if inserted.rowcount < 1:
        return 0
    # Beta 82: COALESCE — com coins NULL o prêmio sumia (NULL + valor =
    # NULL) mas a linha de idempotência acima já estava consumida.
    # Beta 117: username BLOB nao casava o UPDATE e o award queimava sem
    # pagar; CAST casa e, sem linha atingida, o award e desfeito.
    # Ciclo 10 (P1 PG): clamp no teto int4 — saldo colado em
    # 2147483647 + premio estourava a coluna INTEGER do PG (500);
    # o CASE iguala os dois bancos (SQLite clampava nada).
    paid = conn.execute(
        "UPDATE users SET coins = CASE WHEN COALESCE(CAST(coins AS INTEGER), 0) > 2147483647 - ? THEN 2147483647 ELSE COALESCE(CAST(coins AS INTEGER), 0) + ? END WHERE CAST(username AS TEXT) = ?",
        (int(amount), int(amount), username))
    if paid.rowcount < 1:
        conn.execute(
            "DELETE FROM game_coin_awards WHERE CAST(game_id AS TEXT) = ? AND CAST(username AS TEXT) = ?",
            (game_id, username))
        return 0
    return int(amount)


# Beta 140 (500#123/#125/#132): rendimento decrescente das moedas.
# Premios 1-3 do dia (UTC) pagam integral, 4-6 pagam metade (piso) e
# do 7o em diante nao pagam. Vale por par de adversarios no PvP e por
# faixa de bot muito fraco no modo bot (ver os helpers abaixo).
COIN_DIMINISHING_FULL = 3
COIN_DIMINISHING_HALF_UNTIL = 6
# Bot com rating ate este tanto abaixo do jogador e "muito fraco".
BOT_WEAK_RATING_GAP = 400


def _coin_awards_today(conn, username: str, game_id: str, game_type: str,
                       opponent=None, bot_rating_max=None) -> int:
    """Beta 140: premios de moedas ja concedidos hoje (dia UTC).

    Conta linhas de game_coin_awards do jogador, fora a partida atual,
    cuja partida e do tipo pedido; no PvP exige o mesmo adversario em
    qualquer cor e no bot exige bot_rating ate o teto da faixa fraca.
    CAST em tudo: linha legada em BLOB (id, nome, tipo, data, rating)
    conta igual a linha em texto, senao o farm escapava pelo BLOB.
    Premio queimado (amount 0) tambem conta: ele ja passou do teto.
    """
    sql = (
        "SELECT COUNT(*) AS total FROM game_coin_awards a "
        "JOIN games g ON CAST(g.id AS TEXT) = CAST(a.game_id AS TEXT) "
        "WHERE CAST(a.username AS TEXT) = ? "
        "AND CAST(a.game_id AS TEXT) <> ? "
        "AND CAST(g.game_type AS TEXT) = ? "
        "AND substr(CAST(a.created_at AS TEXT), 1, 10) = substr(datetime('now'), 1, 10)"
    )
    params = [_as_text(username), _as_text(game_id), _as_text(game_type)]
    if opponent is not None:
        # Adversario em qualquer cor: trocar de cor nao zera a conta.
        sql += " AND (CAST(g.white_user AS TEXT) = ? OR CAST(g.black_user AS TEXT) = ?)"
        params.extend((_as_text(opponent), _as_text(opponent)))
    if bot_rating_max is not None:
        sql += " AND CAST(g.bot_rating AS INTEGER) <= ?"
        params.append(int(bot_rating_max))
    row = conn.execute(sql, params).fetchone()
    return max(0, _safe_int(row['total'], 0)) if row else 0


def _burn_coin_award(conn, game_id: str, username: str,
                     white_user: str, black_user: str) -> int:
    """Beta 140: grava o premio como 0 para o retry nao pagar depois.

    award_game_coins recusa amount 0, entao o INSERT e direto. So
    queima quem pagaria de verdade (participante da linha, conta
    existente, partida nao restaurada): convidado/bot/fantasma nao
    ganham linha de idempotencia a toa. Retorna sempre 0.
    """
    username = _as_text(username)
    if not username or username.startswith(('Bot:', 'Convidado_')):
        return 0
    if username not in (white_user, black_user):
        return 0
    if _current_game_is_restored(conn, game_id):
        return 0
    if conn.execute(
            "SELECT 1 FROM game_coin_awards WHERE CAST(game_id AS TEXT) = ? "
            "AND CAST(username AS TEXT) = ? LIMIT 1",
            (game_id, username)).fetchone():
        return 0
    if not conn.execute(
            "SELECT 1 FROM users WHERE CAST(username AS TEXT) = ?",
            (username,)).fetchone():
        return 0
    conn.execute(
        "INSERT OR IGNORE INTO game_coin_awards (game_id, username, amount) VALUES (?, ?, 0)",
        (game_id, username))
    return 0


def _pay_diminished_coins(conn, game_id: str, username: str, amount: int,
                          awards_today: int, white_user: str, black_user: str) -> int:
    """Beta 140: aplica o fator do dia e paga (ou queima) o premio."""
    if amount <= 0:
        return 0
    if awards_today < COIN_DIMINISHING_FULL:
        diminished = amount
    elif awards_today < COIN_DIMINISHING_HALF_UNTIL:
        diminished = amount // 2
    else:
        diminished = 0
    if diminished <= 0:
        # Fator 0 (ou metade de 1 moeda, que arredonda para 0): queima
        # o premio para uma nova tentativa amanha nao pagar integral.
        return _burn_coin_award(conn, game_id, username, white_user, black_user)
    return award_game_coins(conn, game_id, username, diminished)


# Beta 189 (300#100): premios contra bot por ritmo (vitoria/empate)
# em fonte unica; mesmos valores da tabela literal antiga.
GAME_BOT_COINS_BY_MODE = {'bullet': {'win': 3, 'draw': 1}, 'blitz': {'win': 5, 'draw': 1}, 'rapid': {'win': 8, 'draw': 2}, 'custom': {'win': 5, 'draw': 1}}
# Beta 215 (MELHORIAS_300 #100, parcial): piso de meios-lances
# das moedas contra bot numa fonte so, com o MESMO valor de
# antes (10). Vitoria/empate contra bot so pagam com partida
# de verdade; o mesmo valor de PVP_COINS_MIN_PLIES segue em
# PVP_COINS_MIN_PLIES (igualdade documentada na Beta 189).
GAME_BOT_COINS_MIN_PLIES = 10  # meios-lances minimos p/ pagar moedas contra bot


def award_bot_coins(conn, game_id: str, username: str, winner: str, player_is_white: bool, time_initial: int, time_increment: int) -> int:
    # Beta 97: vitória E empate contra bot só pagam com partida de verdade
    # (10+ meios-lances). A Beta 96 só barrou o empate; mate/timeout curto
    # repetido contra bot fraco ainda farmava moedas sem jogar.
    game_id = _as_text(game_id)  # Beta 116: id em BLOB casa com CAST abaixo
    username = _as_text(username)  # Beta 140: nome em BLOB casa com a linha
    winner = _as_text(winner)
    time_initial = _clamp_time_initial(time_initial)  # Beta 121: ritmo sem teto nao classifica
    time_increment = _clamp_time_increment(time_increment)  # Beta 116/121
    row = conn.execute(
        # Beta 141: classic_mode entra para o teto de bot fraco usar o
        # rating do modo classico jogado (ver abaixo), nao o online.
        "SELECT history, fen, white_user, black_user, winner, bot_rating, "
        "classic_mode FROM games WHERE CAST(id AS TEXT) = ?", (game_id,)).fetchone()
    if row is None:
        return 0
    # Beta 140: cor e vencedor vem da linha, nao do argumento. Quem
    # chamava com player_is_white trocado pagava a derrota como vitoria
    # (e vice-versa); vencedor gravado divergente do argumento nao paga
    # nem queima o premio, para o retry com o dado certo ainda liquidar.
    white_user = _as_text(row['white_user'])
    black_user = _as_text(row['black_user'])
    recorded_winner = _as_text(row['winner'])
    if recorded_winner in ('white', 'black', 'draw') and recorded_winner != winner:
        return 0
    if username == white_user:
        player_is_white = True
    elif username == black_user:
        player_is_white = False
    else:
        return 0
    # Beta 135 (500#133): historico que nao replaya ate o FEN nao paga.
    if not _history_replays_to_fen(row['history'], row['fen']):
        return 0
    player_won = (winner == 'white' and player_is_white) or (winner == 'black' and not player_is_white)
    if (player_won or winner == 'draw') and _valid_plies(_normalize_history(row['history'])) < GAME_BOT_COINS_MIN_PLIES:  # Beta 189: mesmo piso de PVP_COINS_MIN_PLIES (10); Beta 215: nomeado
        # Excecao: empate por material insuficiente (rei pelado) e real.
        if winner != 'draw':
            return 0
        try:
            if not chess.Board(_as_text(row['fen'])).is_insufficient_material():
                return 0
        except Exception:
            return 0
    mode = categorize_time_control(time_initial, time_increment)
    table = GAME_BOT_COINS_BY_MODE  # Beta 189 (300#100): tabela nomeada, mesmos valores
    values = table.get(mode, table['blitz'])
    amount = values['win'] if player_won else values['draw'] if winner == 'draw' else 0
    if amount <= 0:
        return 0
    # Beta 140 (500#125): bot muito fraco (400+ abaixo do jogador) tem
    # rendimento decrescente no dia, contando so premios contra bots
    # ate o mesmo teto de rating. Bot na faixa ou acima paga integral
    # sempre, sem contar nem ser contado.
    player_row = conn.execute(
        "SELECT rating FROM users WHERE CAST(username AS TEXT) = ?",
        (username,)).fetchone()
    player_rating = (max(GAME_RATING_PLAUSIBLE_MIN, min(GAME_RATING_PLAUSIBLE_MAX, _safe_int(player_row['rating'], NEW_ACCOUNT_RATING) or NEW_ACCOUNT_RATING))
                     if player_row else NEW_ACCOUNT_RATING)  # Beta 185 (300#100): clamp/reserva nomeados
    # Beta 141: em partida classica (Bermuda) o "muito fraco" e medido
    # contra o rating daquele modo, nao contra o online — com o online,
    # quem e forte no Bermuda mas fraco no online farmava bot fraco do
    # Bermuda sem rendimento decrescente (e o inverso era contido sem
    # ser farm). Modo fora do catalogo (corrompido
    # ou treino comum) mantem o rating online. Perfil ausente ou rating
    # corrompido (ilegivel, <= 0 ou acima do teto plausivel) tambem cai
    # para o online; valor positivo abaixo do piso e saneado para 100,
    # como na cura de rating de core/rating.py.
    _classic_mode = _as_text(row['classic_mode'])
    if _classic_mode in CLASSIC_MODES:
        _profile_row = conn.execute(
            "SELECT rating FROM classic_profiles "
            "WHERE CAST(username AS TEXT) = ? AND CAST(mode AS TEXT) = ?",
            (username, _classic_mode)).fetchone()
        if _profile_row is not None:
            _profile_rating = _safe_int(_profile_row['rating'], _TIME_SENTINEL)
            if 0 < _profile_rating <= GAME_RATING_PLAUSIBLE_MAX:
                player_rating = max(GAME_RATING_PLAUSIBLE_MIN, _profile_rating)
    weak_ceiling = player_rating - BOT_WEAK_RATING_GAP
    if clamp_bot_rating(row['bot_rating']) <= weak_ceiling:
        awards_today = _coin_awards_today(
            conn, username, game_id, 'bot', bot_rating_max=weak_ceiling)
        return _pay_diminished_coins(
            conn, game_id, username, amount, awards_today, white_user, black_user)
    return award_game_coins(conn, game_id, username, amount)


# Beta 72: moedas PvP só com partida de verdade (anti-farm de empate/
# desistência imediata combinados entre duas contas).
PVP_COINS_MIN_PLIES = 10
# Beta 189 (300#100): premios PvP por ritmo (vitoria/empate) em fonte
# unica; mesmos valores da tabela literal antiga.
GAME_PVP_COINS_BY_MODE = {'bullet': {'win': 15, 'draw': 5}, 'blitz': {'win': 30, 'draw': 10}, 'rapid': {'win': 50, 'draw': 15}, 'custom': {'win': 25, 'draw': 5}}


def award_pvp_coins(conn, game_id: str, white_user: str, black_user: str, winner: str, time_initial: int, time_increment: int, current_user: str = '') -> int:
    # Beta 72: ponto central de todas as concessões de moedas PvP
    # (move/resign/draw/timeout/fila). Histórico com menos de 10
    # meios-lances não paga nada para nenhum dos dois. O histórico é lido
    # do banco (todos os chamadores gravam o fim antes de pagar), então
    # nenhum caminho novo escapa da regra por esquecer de conferir.
    game_id = _as_text(game_id)  # Beta 116: idem award_bot_coins
    winner = _as_text(winner)  # Beta 140: vencedor em BLOB decodifica
    current_user = _as_text(current_user)
    time_initial = _clamp_time_initial(time_initial)  # Beta 121
    time_increment = _clamp_time_increment(time_increment)  # Beta 116/121
    row = conn.execute(
        "SELECT history, fen, white_user, black_user, winner "
        "FROM games WHERE CAST(id AS TEXT) = ?", (game_id,)).fetchone()
    # Beta 135 (500#133): idem bot — replay legal ate o FEN ou nao paga.
    if row is None or _valid_plies(_normalize_history(row['history'])) < PVP_COINS_MIN_PLIES \
            or not _history_replays_to_fen(row['history'], row['fen']):
        return 0
    # Beta 140: as cores vem da linha, nao dos argumentos (chamador com
    # white/black trocados pagava o perdedor); vencedor gravado
    # divergente do argumento nao paga nem queima premio de ninguem.
    white_user = _as_text(row['white_user'])
    black_user = _as_text(row['black_user'])
    recorded_winner = _as_text(row['winner'])
    if recorded_winner in ('white', 'black', 'draw') and recorded_winner != winner:
        return 0
    mode = categorize_time_control(time_initial, time_increment)
    table = GAME_PVP_COINS_BY_MODE  # Beta 189 (300#100): tabela nomeada, mesmos valores
    values = table.get(mode, table['blitz'])
    white_amount = values['win'] if winner == 'white' else values['draw'] if winner == 'draw' else 0
    black_amount = values['win'] if winner == 'black' else values['draw'] if winner == 'draw' else 0
    # Beta 135 (500#165): pagamento dos dois em ordem canonica de
    # username (mesma trava de linha no PG, sem ciclo entre partidas).
    # Beta 140 (500#123/#132): cada lado tem rendimento decrescente por
    # par/dia — premios de hoje contra o mesmo adversario (qualquer
    # cor) contam; empate conta para os dois, derrota nao gera premio.
    paid = {}
    for _name, _opponent, _amount in sorted(
            ((white_user, black_user, white_amount),
             (black_user, white_user, black_amount)),
            key=lambda item: item[0] or ''):
        if _amount <= 0:
            paid[_name] = paid.get(_name, 0)
            continue
        _awards_today = _coin_awards_today(
            conn, _name, game_id, 'pvp', opponent=_opponent)
        paid[_name] = paid.get(_name, 0) + _pay_diminished_coins(
            conn, game_id, _name, _amount, _awards_today, white_user, black_user)
    return paid.get(current_user, 0)


def _current_game_id() -> str:
    try:
        return str((request.view_args or {}).get('game_id') or '')
    except RuntimeError:
        return ''

def _resolve_game_id(game_id):
    """Beta 116: game_id explícito; None mantém a compatibilidade do
    chamador legado dentro da rota (ambiente), mas sem rota e sem id
    o resultado é '' e quem chama falha fechado, sem liquidar nada."""
    if game_id is None:
        return _current_game_id()
    return _as_text(game_id)


def _settlement_claimed(conn, kind: str, game_id: str) -> bool:
    """Beta 116: claim já consumido, reconhecendo linha prévia em BLOB."""
    return bool(conn.execute(
        "SELECT 1 FROM game_result_settlements "
        "WHERE CAST(game_id AS TEXT) = ? AND CAST(kind AS TEXT) = ? LIMIT 1",
        (_as_text(game_id), _as_text(kind))).fetchone())


def claim_result_settlement(conn, kind: str, game_id=None) -> bool:
    # Beta 116: antes, fora de rota (game_id ambiente vazio) devolvia
    # True sem gravar claim nenhum e a liquidação repetia a cada
    # chamada. Sem partida identificada, não liquida (fail-closed).
    game_id = _resolve_game_id(game_id)
    kind = _as_text(kind)
    if not game_id or not kind:
        return False
    # Beta 122: claim de partida inexistente consumia idempotencia
    # fantasma (e missoes do bot liquidavam sem partida); a linha em
    # games precisa existir, como nos helpers de rating da Beta 121.
    if not conn.execute(
            "SELECT 1 FROM games WHERE CAST(id AS TEXT) = ?", (game_id,)).fetchone():
        return False
    if _settlement_claimed(conn, kind, game_id):  # Beta 116: prévia em BLOB
        return False
    inserted = conn.execute(
        "INSERT OR IGNORE INTO game_result_settlements (game_id, kind) VALUES (?, ?)",
        (game_id, kind)
    )
    return inserted.rowcount >= 1


def update_pvp_rating_transaction(conn, white_user: str, black_user: str, winner: str, game_id=None):
    # Beta 294: classe da partida decide o rating online (bullet/blitz/rapid).
    _row = conn.execute("SELECT time_initial, time_increment FROM games WHERE CAST(id AS TEXT) = ?",
                        (_resolve_game_id(game_id),)).fetchone()
    _mode = categorize_time_control(_row['time_initial'], _row['time_increment']) if _row else 'blitz'
    return settle_pvp_ratings(conn, _resolve_game_id(game_id), white_user, black_user, winner, _mode)

def _release_claim_if_unrecorded(conn, kind, game_id, rating_kind, expected_users=()):
    # Beta 117 (#42): settle que nao gravou registro (winner/conta/modo
    # invalidos ou loop esgotado) nao queima o claim — retry valido
    # liquida depois. Com registro, o claim fica (idempotencia).
    # Beta 120: liquidação PARCIAL (um jogador registrou, o outro não —
    # ex.: loop otimista do segundo esgotou) também libera o claim:
    # antes, qualquer registro mantinha o claim consumido e o retry
    # nunca completava o jogador que faltava. Com expected_users, só
    # mantém o claim se TODOS os esperados tiverem registro; o settle
    # do retry pula quem já registrou (_already_recorded), sem duplicar.
    # Sem expected_users (liquidação de um jogador só, ex.: Bermuda
    # contra bot), vale a regra antiga: qualquer registro mantém.
    expected = []
    for _user in expected_users or ():
        _name = _as_text(_user)
        if _name and _name not in expected:
            expected.append(_name)
    if expected:
        recorded_users = {
            _as_text(_row['username']) for _row in conn.execute(
                "SELECT username FROM game_rating_results WHERE CAST(game_id AS TEXT) = ? "
                "AND CAST(kind AS TEXT) = ?", (game_id, rating_kind)).fetchall()
        }
        complete = all(_name in recorded_users for _name in expected)
    else:
        complete = conn.execute(
            "SELECT 1 FROM game_rating_results WHERE CAST(game_id AS TEXT) = ? "
            "AND CAST(kind AS TEXT) = ? LIMIT 1", (game_id, rating_kind)).fetchone() is not None
    if not complete:
        conn.execute(
            "DELETE FROM game_result_settlements WHERE CAST(game_id AS TEXT) = ? "
            "AND CAST(kind AS TEXT) = ?", (game_id, kind))
        logger.warning("claim %s liberado sem registro completo: game %s", kind, game_id)
        return True
    return False


def _resign_without_valid_moves(conn, game_id) -> bool:
    """Beta 131 (500#121/#122): desistência sem nenhum meio-lance válido
    não liquida rating (online, Bermuda PvP/Bot nem calibração) — a
    partida encerra normal, mas ninguém ganha/perde ponto sem jogar.
    Guarda central lida do banco (status já gravado 'resigned' por todos
    os caminhos antes de liquidar); com 1+ lance válido, nada muda.
    Moedas/missões/selos têm regras próprias e não são tocados aqui."""
    row = conn.execute(
        "SELECT status, history FROM games WHERE CAST(id AS TEXT) = ?",
        (_as_text(game_id),)).fetchone()
    return bool(row and _as_text(row['status']) == 'resigned'
                and _valid_plies(_normalize_history(row['history'])) == 0)


def update_pvp_game_ratings(conn, white_user: str, black_user: str, winner: str, game_id=None):
    """Fim de partida entre jogadores: Rankeada atualiza o rating Capybara Chess; Bermuda, o rating Bermuda do ritmo."""
    game_id = _resolve_game_id(game_id)  # Beta 116: explícito, sem depender da rota
    if not game_id:
        return 0
    game = conn.execute("SELECT rated, classic_mode FROM games WHERE CAST(id AS TEXT) = ?", (game_id,)).fetchone()
    if not game:
        return 0
    # Beta 131 (500#121/#122): resign sem lance válido não liquida nem
    # consome o claim (antes do claim, como as validações abaixo).
    if _resign_without_valid_moves(conn, game_id):
        return 0
    # Beta 89: rated em texto ('0') é truthy — partida amigável corrompida
    # liquidava rating Capybara Chess. Saneia antes de decidir (mesma família).
    # Beta 105 (MELHORIAS_300 #26): o claim era consumido ANTES da decisão
    # rated/classic — partida amistosa sem modo queimava o claim e, se o
    # jogo virasse ranqueado depois, a liquidação se perdia para sempre.
    # Só consome o claim quando há de fato algo a liquidar.
    # Beta 117 (#42): winner/jogadores validados ANTES do claim.
    white_user, black_user, winner = _as_text(white_user), _as_text(black_user), _as_text(winner)
    if winner not in ('white', 'black', 'draw') or not white_user or not black_user \
            or white_user == black_user or white_user.startswith('Bot:') or black_user.startswith('Bot:'):
        return 0
    if _safe_int(game['rated'], 0):
        if not claim_result_settlement(conn, 'pvp_rating', game_id):
            return 0
        result = update_pvp_rating_transaction(conn, white_user, black_user, winner, game_id=game_id)
        _release_claim_if_unrecorded(conn, 'pvp_rating', game_id, 'online', (white_user, black_user))  # Beta 120: parcial libera
        return result
    if _as_text(game['classic_mode']):  # Beta 100: BLOB não liquidava Bermuda em silêncio
        if not claim_result_settlement(conn, 'pvp_rating', game_id):
            return 0
        result = settle_bermuda_pvp_rating(conn, game_id, _as_text(game['classic_mode']), white_user, black_user, winner, CLASSIC_MODES)
        _release_claim_if_unrecorded(conn, 'pvp_rating', game_id, 'bermuda', (white_user, black_user))  # Beta 120: parcial libera
        return result
    return 0

def parse_request_integer(data: dict, field: str, default: int) -> int | None:
    value = data.get(field, default)
    if isinstance(value, bool):
        return None
    if isinstance(value, int):
        return value
    if isinstance(value, str) and value.isascii() and value.isdigit():
        # Beta 83: string com mais de 4300 dígitos estoura ValueError no
        # int() (limite do Python) — inválido volta None, como o contrato.
        try:
            return int(value)
        except ValueError:
            return None
    return None

def board_from_game_state(fen: str, history: list[dict]) -> chess.Board:
    board = chess.Board()
    try:
        for item in history:
            # Beta 72: item corrompido vira ValueError tratável, não 500.
            if not isinstance(item, dict) or not isinstance(item.get('uci'), str):
                raise ValueError('Histórico contém item inválido.')
            move = chess.Move.from_uci(item['uci'])
            if not board.is_legal(move):
                raise ValueError('Histórico contém lance ilegal.')
            board.push(move)
    except (KeyError, TypeError, ValueError) as error:
        raise ValueError('Histórico de lances inválido; não é possível validar regras dependentes de repetição.') from error

    if board.fen() != fen:
        raise ValueError('Histórico de lances não corresponde à posição atual.')
    return board

def _safe_board_origin(fen: str, history: list[dict]):
    """_safe_board + origem do tabuleiro (ciclo 16, latencia).

    Devolve (board, origem): 'strict' = reconstrucao estrita do
    historico fechou com o FEN (board_from_game_state); 'counters'
    = divergencia so nos contadores, tabuleiro do historico com
    contadores corrigidos; 'fen' = fallback so do FEN, sem
    historico de repeticao; None = nem o FEN presta. Quem reusa
    tabuleiro entre secoes do mesmo poll (/state) so pode reusar
    'strict': reusar fallback mudaria draw_claimable de linha
    legada divergente. _safe_board segue sendo o wrapper de
    sempre p/ os demais chamadores.
    """
    # Beta 120: FEN gravado em BLOB derrubava o chamador (comparação
    # board.fen() != bytes e chess.Board(bytes) não são o caminho
    # tolerante) — decodifica na entrada, como os demais campos.
    fen = _as_text(fen)
    # Beta 93: chess.Board(int) levanta AttributeError, não ValueError —
    # capturar também TypeError/AttributeError como defesa em profundidade.
    try:
        return board_from_game_state(fen, history), 'strict'
    except (ValueError, TypeError, AttributeError):
        pass
    # Beta 132 (500#117): FEN divergente so nos contadores (halfmove/
    # fullmove) nao pode apagar o historico de repeticao. Se pecas, vez,
    # roque e en passant batem com o reconstruido, aceita o tabuleiro do
    # historico corrigindo so os contadores; divergencia material segue
    # caindo para o FEN gravado.
    try:
        _rebuilt = chess.Board()
        for _item in history or []:
            if not isinstance(_item, dict) or not isinstance(_item.get('uci'), str):
                raise ValueError('item invalido')
            _mv = chess.Move.from_uci(_item['uci'].strip().lower())
            if not _rebuilt.is_legal(_mv):
                raise ValueError('lance ilegal')
            _rebuilt.push(_mv)
        _stored = chess.Board(fen)
        if _rebuilt.fen().split()[:GAME_FEN_COMPARE_FIELD_COUNT] == _stored.fen().split()[:GAME_FEN_COMPARE_FIELD_COUNT]:
            _rebuilt.halfmove_clock = _stored.halfmove_clock
            _rebuilt.fullmove_number = _stored.fullmove_number
            return _rebuilt, 'counters'
    except (ValueError, TypeError, AttributeError):
        pass
    try:
        return chess.Board(fen), 'fen'
    except (ValueError, TypeError, AttributeError):
        return None, None


def _safe_board(fen: str, history: list[dict]):
    """Tabuleiro tolerante a histórico divergente (Beta 52).

    board_from_game_state levanta ValueError se o histórico gravado não
    fecha com o FEN (dado antigo/corrompido, escrita interrompida). Sem
    proteção, /move, /claim_draw, /claim_timeout e /draw_offer respondiam
    500 a cada chamada e a partida travava (reproduzido com histórico
    corrompido no banco). Cai para o tabuleiro do FEN, mesmo caminho do
    resgate do bot no /state (Beta 44); se o FEN também estiver inválido,
    devolve None e o chamador responde erro tratável em vez de 500.
    Ciclo 16: wrapper de _safe_board_origin, comportamento identico.
    """
    return _safe_board_origin(fen, history)[0]


def _effective_turn(row, board=None):
    """Beta 100: vez efetiva tolerante a `turn` corrompido.

    A Beta 93 decodificou o /state, mas as rotas de ESCRITA liam
    row['turn'] cru: BLOB b'w' estourava 500 no json.dumps do histórico
    e texto inválido ('x') pulava as duas guardas de turno do /move
    (lance do lado errado com 200), fazia o /claim_timeout liquidar a
    bandeira do lado errado e o /claim_draw deixar o jogador errado
    reivindicar — tudo reproduzido por HTTP na Beta 100. Turno válido
    volta como está; inválido cai para a vez do FEN (fonte da verdade
    do _safe_board); FEN podre devolve None e o chamador responde 409.
    """
    # Beta 121: com FEN valido, a vez do FEN vence SEMPRE — turn
    # valido mas divergente deixava jogar a peca do adversario (a
    # guarda de turno do /move confiava no campo gravado).
    if board is not None:
        return 'w' if board.turn == chess.WHITE else 'b'
    try:
        fen = _as_text(row['fen'])
    except (KeyError, IndexError, TypeError):
        fen = ''
    if has_valid_fen(fen):
        try:
            return 'w' if chess.Board(fen).turn == chess.WHITE else 'b'
        except (ValueError, TypeError, AssertionError):
            pass
    turn = _as_text(row['turn'])
    if turn in ('w', 'b'):
        return turn
    try:
        _hist = row['history']
    except (KeyError, IndexError, TypeError):
        _hist = []
    board = _safe_board(fen, _normalize_history(_hist))
    if board is None:
        return None
    return 'w' if board.turn == chess.WHITE else 'b'

def _current_game_is_restored(conn, game_id=None) -> bool:
    """Partidas restauradas do navegador (após perda de dados) não alteram rating, moedas, missões nem selos."""
    # Beta 116: game_id explícito (None = compatibilidade legada na
    # rota). Sem partida identificada devolve True: quem concede
    # recompensa falha fechado em vez de pagar partida restaurada.
    game_id = _resolve_game_id(game_id)
    if not game_id:
        return True
    row = conn.execute("SELECT restored, assisted FROM games WHERE CAST(id AS TEXT) = ?", (game_id,)).fetchone()
    # Beta 91: texto/BLOB '0' é truthy em Python — saneia antes de decidir
    # (com o valor cru, partida normal perdia moedas/missões/selo em silêncio).
    # Beta 121: 'true'/'yes'/'sim' tambem contam como restaurada/assistida
    # (o _safe_int devolvia 0 e a partida pagava como limpa).
    def _flag(value):
        return bool(_safe_int(value, 0)) or _as_text(value).strip().lower() in ('true', 'yes', 'sim')
    return bool(row and (_flag(row['restored']) or _flag(row['assisted'])))


def update_classic_rating_result(
    conn, game_type: str, classic_mode: str, classic_bot_number: int,
    bot_rating: int, white_user: str, black_user: str, winner: str, game_id=None
) -> int:
    game_id = _resolve_game_id(game_id)  # Beta 116
    # Beta 105 (MELHORIAS_300 #26): idem — valida game_type/modo/bot/winner
    # antes de consumir o claim da liquidação Bermuda.
    if _current_game_is_restored(conn, game_id):
        return 0
    # Beta 131 (500#121/#122): resign Bermuda contra bot sem lance
    # válido não liquida rating nem consome o claim.
    if _resign_without_valid_moves(conn, game_id):
        return 0
    # Beta 121: game_id inexistente nao liquida Bermuda fantasma.
    if not conn.execute("SELECT 1 FROM games WHERE CAST(id AS TEXT) = ?", (game_id,)).fetchone():
        return 0
    game_type, winner = _as_text(game_type), _as_text(winner)  # Beta 117: claim_draw BLOB
    if game_type != 'bot' or _as_text(classic_mode) not in CLASSIC_MODES or not classic_bot_number \
            or winner not in ('white', 'black', 'draw'):
        return 0
    if not claim_result_settlement(conn, 'classic_rating', game_id):
        return 0
    result = settle_bermuda_rating(
        conn, game_id, game_type, classic_mode, classic_bot_number, bot_rating,
        white_user, black_user, winner, CLASSIC_MODES
    )
    _release_claim_if_unrecorded(conn, 'classic_rating', game_id, 'bermuda')  # Beta 117
    return result

def _retry_incomplete_settlement(conn, game_id, game_type, white_user, black_user,
                                 winner, rated, classic_mode, classic_bot_number,
                                 bot_rating):
    """Beta 121 (#42): partida encerrada com liquidação incompleta
    (claim parcial liberado e ninguém retentou) liquida no próximo
    /state autorizado, uma vez, sem duplicar registro existente.

    Só age se falta registro de algum esperado; quem já registrou é
    pulado pelo settle (_already_recorded). Claim presente mas sem
    registro completo é liberado antes, para o retry não travar nele.
    """
    if winner not in ('white', 'black', 'draw'):
        return False
    # Beta 131 (500#121/#122): resign sem lance válido nunca liquida;
    # sem isto o retry tentaria (e liberaria o claim) a cada poll.
    if _resign_without_valid_moves(conn, game_id):
        return False
    if game_type == 'pvp' and (rated or classic_mode in CLASSIC_MODES):
        if not white_user or not black_user or white_user == black_user:
            return False
        if white_user.startswith('Bot:') or black_user.startswith('Bot:'):
            return False
        kind = 'online' if rated else 'bermuda'
        recorded = {_as_text(r['username']) for r in conn.execute(
            "SELECT username FROM game_rating_results WHERE CAST(game_id AS TEXT) = ? "
            "AND CAST(kind AS TEXT) = ?", (game_id, kind)).fetchall()}
        if {white_user, black_user} <= recorded:
            return False
        # Conta apagada nao liquida nem fica retentando a cada poll.
        for _name in (white_user, black_user):
            if _name not in recorded and not conn.execute(
                    "SELECT 1 FROM users WHERE CAST(username AS TEXT) = ?",
                    (_name,)).fetchone():
                return False
        _release_claim_if_unrecorded(conn, 'pvp_rating', game_id, kind,
                                     (white_user, black_user))
        update_pvp_game_ratings(conn, white_user, black_user, winner, game_id=game_id)
        return True
    if game_type == 'bot' and classic_mode in CLASSIC_MODES and classic_bot_number:
        bot_is_white = white_user.startswith('Bot:')
        player = black_user if bot_is_white else white_user
        if not player or player.startswith('Bot:'):
            return False
        if conn.execute(
                "SELECT 1 FROM game_rating_results WHERE CAST(game_id AS TEXT) = ? "
                "AND CAST(username AS TEXT) = ? AND CAST(kind AS TEXT) = 'bermuda'",
                (game_id, player)).fetchone():
            return False
        if not conn.execute("SELECT 1 FROM users WHERE CAST(username AS TEXT) = ?",
                            (player,)).fetchone():
            return False
        _release_claim_if_unrecorded(conn, 'classic_rating', game_id, 'bermuda')
        update_classic_rating_result(
            conn, game_type, classic_mode, classic_bot_number, bot_rating,
            white_user, black_user, winner, game_id=game_id)
        return True
    return False


def update_missions_progress(
    conn, username: str, mode: str, bot_rating: int, result: str,
    player_color: str, termination_status: str, history: list[dict],
    game_id=None, _report=None
) -> list[int]:
    # Beta 116: game_id explícito para o registro da conquista;
    # _report (interno) recebe as missões cuja guarda esgotou, para o
    # chamador não consumir o claim de uma escrita não confirmada.
    game_id = _resolve_game_id(game_id)
    # Beta 72: histórico/bot_rating corrompidos não derrubam as missões.
    history = _normalize_history(history)
    username = _as_text(username)
    # Beta 105 (MELHORIAS_300 #25): defesa em profundidade — convidado e
    # bot não têm missões; sem conta real, nem insere as linhas.
    if not username or username.startswith('Bot:') or username.startswith('Convidado_'):
        return []
    # Beta 105 (#24): rating de bot fora da faixa (ex.: 10^9) não completa
    # missão wins_2000 de graça; 0 (desconhecido) continua 0.
    bot_rating = _safe_int(bot_rating, 0)
    if bot_rating:
        bot_rating = clamp_bot_rating(bot_rating, GAME_BOT_RATING_DEFAULT)
    cursor = conn.cursor()
    # Beta 117: missao em BLOB nao casa a PK; insert so sem linha (CAST).
    # Beta 290 (delay do mate): era executemany de 102 INSERTs -- no
    # psycopg2 isso sao 102 round-trips sequenciais Render<->Neon
    # dentro da transacao do lance terminal, antes de responder.
    # Agora e UMA consulta com VALUES de todas as missoes.
    _values_sql = ', '.join('(?, ?)' for _m in MISSION_DEFINITIONS)
    _values_params = []
    for _m in MISSION_DEFINITIONS:
        _values_params.extend((username, _m[0]))
    cursor.execute(
        # WITH antes do INSERT: sintaxe valida em SQLite e PostgreSQL.
        f"WITH v(username, mission_id) AS (VALUES {_values_sql}) "
        "INSERT INTO missions (username, mission_id) "
        "SELECT v.username, v.mission_id FROM v WHERE NOT EXISTS "
        "(SELECT 1 FROM missions WHERE CAST(missions.username AS TEXT) = CAST(v.username AS TEXT) "
        "AND CAST(missions.mission_id AS TEXT) = CAST(v.mission_id AS TEXT))",
        tuple(_values_params))
    p_row = cursor.execute("SELECT rating FROM classic_profiles WHERE CAST(username AS TEXT) = ? AND CAST(mode AS TEXT) = ?", (username, mode)).fetchone()
    _raw_profile = _safe_int(p_row['rating'], GAME_PROFILE_RATING_FALLBACK) if p_row else GAME_PROFILE_RATING_FALLBACK  # Beta 72: NULL defensivo
    # Beta 121: profile_rating clampado — corrompido gigante/negativo
    # distorcia o upset (nunca/sempre) sem relacao com o jogo real.
    profile_rating = max(GAME_RATING_PLAUSIBLE_MIN, min(GAME_RATING_PLAUSIBLE_MAX, _raw_profile)) if _raw_profile > 0 else GAME_PROFILE_RATING_FALLBACK  # Beta 185 (300#100): so o clamp nomeado; o 1200 e o padrao do perfil
    player_turn = 'w' if player_color == 'white' else 'b'
    # Beta 116: histórico legado sem 'turn' usa a paridade do índice,
    # como no abort/player_has_moved; 'turn' válido continua mandando.
    # Beta 121: so lance com UCI valido conta como lance do jogador.
    player_moves = [
        move for index, move in enumerate(history)
        if has_uci_format(move.get('uci') or '')
        and (move.get('turn') if move.get('turn') in ('w', 'b')
            else ('w' if index % 2 == 0 else 'b')) == player_turn]
    # Beta 129 (500#137): eventos derivados do lance REAL reconstruido
    # (UCI legal), nao do SAN gravado — SAN corrompido/adulterado
    # ('xxxx', 'O-O' falso, UCI 'e2e4q') contava captura/roque/xeque/
    # promocao que nao houve. Historico que nao reconstrói: sem eventos.
    captures = castles = checks = promotions = 0
    _recon_ok = True
    _board = chess.Board()
    for _item in history:
        _uci = _item.get('uci') if isinstance(_item, dict) else None
        if not has_uci_format(_uci or ''):
            _recon_ok = False; break
        _mv = chess.Move.from_uci(_uci.lower())  # Beta 129: UCI maiusculo legado
        if not _board.is_legal(_mv):
            _recon_ok = False; break
        _mine = (_board.turn == chess.WHITE) == (player_turn == 'w')
        if _mine:
            captures += int(_board.is_capture(_mv))
            castles += int(_board.is_castling(_mv))
            promotions += int(bool(_mv.promotion))
        _board.push(_mv)
        if _mine:
            checks += int(_board.is_check())
    if not _recon_ok:
        captures = castles = checks = promotions = 0
    is_win = result == 'win'
    # Beta 121: eventos de "partida jogada" exigem partida de verdade
    # (10+ meios-lances validos, como as moedas) — resign sem lances
    # farmava games/games_blitz/games_rapid. Excecao: mate/material
    # reais encerram curto e contam.
    # Beta 129 (500#126): vitoria/empate e derivados tambem exigem
    # partida real (antes so games*); afogamento curto real conta.
    # Beta 135 (500#133): _real_game exige replay legal — contra o
    # FEN gravado quando a partida e conhecida; sem linha (chamada
    # direta legada), o replay legal do historico (_recon_ok) decide.
    _replay_ok = _recon_ok
    if game_id:
        _fen_row = conn.execute(
            "SELECT fen FROM games WHERE CAST(id AS TEXT) = ?", (game_id,)).fetchone()
        if _fen_row is not None:
            _replay_ok = _history_replays_to_fen(history, _fen_row['fen'])
    _real_game = (_replay_ok and (_valid_plies(history) >= GAME_REAL_GAME_MIN_PLIES
                  or termination_status in ('checkmate', 'stalemate', 'insufficient_material', 'dead_position')))
    _win = is_win and _real_game
    events = {
        'games': int(_real_game),
        'wins': int(_win),
        'wins_blitz': int(_win and mode == 'blitz'),
        'wins_bullet': int(_win and mode == 'bullet'),
        'wins_rapid': int(_win and mode == 'rapid'),
        'wins_black': int(_win and player_color == 'black'),
        'wins_white': int(_win and player_color == 'white'),
        'upset_wins': int(_win and bot_rating >= profile_rating + GAME_MISSION_UPSET_RATING_MARGIN),
        'games_blitz': int(_real_game and mode == 'blitz'),
        'games_rapid': int(_real_game and mode == 'rapid'),
        'draws': int(result == 'draw' and _real_game),
        'wins_1000': int(_win and bot_rating >= GAME_MISSION_RATING_1000),
        'wins_1500': int(_win and bot_rating >= GAME_MISSION_RATING_1500),
        'checkmate_wins': int(_win and termination_status == 'checkmate'),
        'quick_wins': int(_win and len(player_moves) <= GAME_MISSION_QUICK_WIN_MAX_PLAYER_MOVES),
        'promotion_games': int(_real_game and promotions > 0),
        'capture_rich_games': int(_real_game and captures >= GAME_MISSION_CAPTURE_RICH_MIN_CAPTURES),
        'castling_games': int(_real_game and castles > 0),
        'check_games': int(_real_game and checks >= GAME_MISSION_CHECK_GAMES_MIN_CHECKS),
        'wins_2000': int(_win and bot_rating >= GAME_MISSION_RATING_2000),
        'no_capture_wins': int(_win and captures == 0),
        'black_wins_2000': int(_win and player_color == 'black' and bot_rating >= GAME_MISSION_RATING_2000),
    }
    # Beta 294: os mesmos eventos reais alimentam as missoes do dia.
    add_daily_progress(conn, username, events)
    newly_completed = []
    # Beta 290: prefetch de todas as missoes em 1 SELECT (era 1 SELECT
    # por missao com evento, ~10 round-trips no fim da partida). A
    # guarda otimista segue igual; so a 1a leitura vem do cache e
    # qualquer retry rele a linha de verdade.
    _mission_cache = {}
    try:
        for _row in cursor.execute(
                "SELECT mission_id, progress, completed FROM missions "
                "WHERE CAST(username AS TEXT) = ?", (username,)).fetchall():
            _mission_cache[_as_text(_row['mission_id'])] = _row
    except Exception:
        _mission_cache = {}
    for mission_id, _title, target, _reward, _difficulty, event_key in MISSION_DEFINITIONS:
        if not events.get(event_key, 0):
            continue
        # Beta 65: UPDATE guardado pelo progresso lido. Duas partidas do mesmo
        # jogador terminando juntas (travas game:{id} diferentes no
        # PostgreSQL) liam o mesmo progresso e a segunda escrita absoluta
        # apagava o incremento da primeira — e as duas podiam registrar a
        # missão como recém-completada. Sem casar, relê a linha e recalcula.
        # Beta 72: 10 tentativas (eram 3), como nas liquidações de rating —
        # esgotar a guarda otimista perdia o progresso da missão.
        settled = False  # Beta 116: escrita confirmada (ou já completa)
        for _attempt in range(GAME_MISSION_PROGRESS_RETRY_ATTEMPTS):
            if _attempt == 0 and _as_text(mission_id) in _mission_cache:
                current = _mission_cache.pop(_as_text(mission_id))
            else:
                current = cursor.execute(
                    "SELECT progress, completed FROM missions WHERE CAST(username AS TEXT) = ? AND CAST(mission_id AS TEXT) = CAST(? AS TEXT)",
                    (username, mission_id)
                ).fetchone()
            if not current:
                # Beta 116: linha some no meio (exclusão concorrente):
                # não é sucesso silencioso, entra no aviso abaixo.
                continue
            # Beta 87 (A1): progress/completed em TEXTO (ex.: 'abc') nunca
            # casava a guarda COALESCE(progress,0)=<saneado> — o progresso
            # se perdia em silêncio para sempre. Cura a linha podre para o
            # valor saneado (casando pelo valor cru com IS) e recomeça.
            # Beta 120: negativo também é podre — completed=-1 é truthy e
            # travava a missão como "já completa" para sempre, e progress
            # muito negativo avançava só 1 por partida sem nunca chegar
            # ao alvo. A cura roda ANTES da conferência de completada e
            # grava clampado: progress >= 0 e completed em {0, 1}
            # (completed negativo vira 0; acima de 1 vira 1).
            raw_progress, raw_completed = current['progress'], current['completed']
            if (not isinstance(raw_progress, int) or not isinstance(raw_completed, int)
                    or raw_progress < 0 or raw_completed not in (0, 1)):
                # Ciclo 10 (P0 PG): a guarda pelo valor cru era
                # "progress IS ?" — o SQLite aceita IS <valor>, o
                # PostgreSQL so IS NULL/TRUE/... (SyntaxError com
                # progress=-5/completed=2, a partida nem encerrava).
                # Mesma guarda sem IS ?: igual ao cru OU os dois NULL.
                cursor.execute(
                    "UPDATE missions SET progress = ?, completed = ? "
                    "WHERE CAST(username AS TEXT) = ? AND CAST(mission_id AS TEXT) = CAST(? AS TEXT) "
                    "AND (progress = ? OR (progress IS NULL AND ? IS NULL)) "
                    "AND (completed = ? OR (completed IS NULL AND ? IS NULL))",
                    (max(0, _safe_int(raw_progress, 0)),
                     1 if _safe_int(raw_completed, 0) > 0 else 0,
                     username, mission_id, raw_progress, raw_progress,
                     raw_completed, raw_completed))
                continue
            if _safe_int(current['completed'], 0):  # Beta 80: completed texto/NULL saneado
                settled = True
                break
            # Beta 78: progress texto/NULL saneado no cálculo (a guarda segue
            # pelo valor cru lido); antes virava TypeError e travava o fim.
            # Beta 80: a guarda comparava com o valor CRU — progress/completed
            # NULL nunca casa (NULL = NULL é falso) e o progresso da missão
            # se perdia em silêncio para sempre. Guarda pelo saneado, como
            # nas liquidações de rating.
            current_progress = max(0, _safe_int(current['progress'], 0))  # Beta 120: nunca negativo
            progress = min(target, current_progress + events.get(event_key, 0))
            completed = int(progress >= target)
            updated = cursor.execute(
                "UPDATE missions SET progress = ?, completed = ? "
                "WHERE CAST(username AS TEXT) = ? AND CAST(mission_id AS TEXT) = CAST(? AS TEXT) AND COALESCE(progress, 0) = ? AND COALESCE(completed, 0) = 0",
                (progress, completed, username, mission_id, current_progress)
            )
            if updated.rowcount < 1:
                continue
            if completed:
                newly_completed.append(mission_id)
                # Registro de onde cada missão foi conquistada (aparece na lista de missões).
                # Beta 134 (500#167): com game_id, o indice unico parcial
                # (core/db.py) e a segunda barreira contra award duplicado
                # da mesma partida; OR IGNORE nao derruba a liquidacao.
                # Award sem partida (game_id NULL) segue insert comum.
                if game_id:
                    cursor.execute("INSERT OR IGNORE INTO mission_awards (username, mission_id, game_id) VALUES (?, ?, ?)", (username, mission_id, game_id))
                else:
                    cursor.execute("INSERT INTO mission_awards (username, mission_id, game_id) VALUES (?, ?, ?)", (username, mission_id, None))
            settled = True
            break
        if not settled:
            # Beta 116 (padrao Beta 105): guarda otimista esgotada sem
            # gravar nao some em silencio; o chamador decide o claim.
            logger.warning("progresso de missao perdido: user %s missao %s sem escrita apos 10 tentativas",
                           username, mission_id)
            if _report is not None:
                _report.setdefault('exhausted', []).append(mission_id)
    return newly_completed

def award_bot_seal_if_earned(conn, username: str, seal: str) -> bool:
    """Selo de um bot oficial apos SEAL_WINS_REQUIRED vitorias limpas
    (qualquer dia, Beta 349). Regra inteira em core/seals.py, a mesma
    do progresso da tela e do backfill de boot."""
    return _award_bot_seal_if_earned(conn, username, seal)


def update_bot_missions_for_result(
    conn, game_type: str, white_user: str, black_user: str, bot_rating: int,
    time_initial: int, time_increment: int, winner: str, termination_status: str,
    history: list[dict], game_id=None
) -> list[int]:
    game_id = _resolve_game_id(game_id)  # Beta 116: explícito
    time_initial = _clamp_time_initial(time_initial)  # Beta 121
    time_increment = _clamp_time_increment(time_increment)  # Beta 116/121
    # Beta 105 (MELHORIAS_300 #25): o claim era consumido ANTES de validar
    # o jogador — partida bot-vs-bot corrompida queimava o claim e a 2ª
    # chamada válida voltava [] sem registrar nada; e convidado ganhava as
    # 101 linhas de missão (só 'Bot:' era excluído). Valida o jogador
    # primeiro (conta real, não bot nem convidado) e só então consome o claim.
    game_type, winner = _as_text(game_type), _as_text(winner)  # Beta 117: BLOB
    if game_type != 'bot' or winner not in ('white', 'black', 'draw') or _current_game_is_restored(conn, game_id):
        return []

    # Beta 93: white/black em BLOB fazia startswith cru estourar 500 DEPOIS
    # do UPDATE de fim (rollback deixava a partida ativa para sempre).
    white_user = _as_text(white_user)
    black_user = _as_text(black_user)
    bot_is_white = bool(white_user and white_user.startswith('Bot:'))
    player_user = black_user if bot_is_white else white_user
    if not player_user or player_user.startswith('Bot:') or player_user.startswith('Convidado_'):
        return []
    # Beta 133: defesa em profundidade — os jogadores declarados
    # precisam bater com a linha gravada da partida; chamador com
    # nome trocado creditava missoes a quem nao jogou.
    _game_row = conn.execute(
        "SELECT white_user, black_user, game_type FROM games WHERE CAST(id AS TEXT) = CAST(? AS TEXT)",
        (game_id,)).fetchone() if game_id else None
    if _game_row is not None and (
            _as_text(_game_row['white_user']) != white_user
            or _as_text(_game_row['black_user']) != black_user
            or _as_text(_game_row['game_type']) != 'bot'):
        return []
    if not game_id or _settlement_claimed(conn, 'bot_missions', game_id):
        return []

    player_color = 'black' if bot_is_white else 'white'
    player_won = (winner == 'white' and player_color == 'white') or (winner == 'black' and player_color == 'black')
    result = 'win' if player_won else ('draw' if winner == 'draw' else 'loss')
    mode = categorize_time_control(time_initial, time_increment)
    if mode == 'custom':
        mode = 'blitz'
    # Beta 116: o claim só é consumido DEPOIS da escrita confirmada.
    # Antes ele era consumido antes e, se a guarda otimista de alguma
    # missão esgotasse, o progresso se perdia para sempre (claim já
    # queimado). O progresso roda sob savepoint: esgotamento ou claim
    # perdido para uma liquidação concorrente desfaz só este trecho,
    # sem tocar o fim da partida gravado pelo chamador na mesma
    # transação, e o claim fica livre para uma nova tentativa.
    savepoint = f"capy_bot_missions_{secrets.token_hex(GAME_BOT_MISSIONS_SAVEPOINT_TOKEN_BYTES)}"
    conn.execute(f"SAVEPOINT {savepoint}")
    try:
        report = {}
        completed = update_missions_progress(
            conn, player_user, mode, bot_rating, result, player_color,
            termination_status, history, game_id=game_id, _report=report
        )
        if report.get('exhausted') or not claim_result_settlement(conn, 'bot_missions', game_id):
            conn.execute(f"ROLLBACK TO SAVEPOINT {savepoint}")
            conn.execute(f"RELEASE SAVEPOINT {savepoint}")
            if report.get('exhausted'):
                logger.warning("missoes do bot nao liquidadas: game %s user %s missoes %s; claim preservado",
                               game_id, player_user, report['exhausted'])
            return []
        conn.execute(f"RELEASE SAVEPOINT {savepoint}")
        return completed
    except Exception:
        try:
            conn.execute(f"ROLLBACK TO SAVEPOINT {savepoint}")
            conn.execute(f"RELEASE SAVEPOINT {savepoint}")
        except Exception:
            pass  # transação externa já condenada; o erro original sobe
        raise

def _creation_limit_error(conn, username):
    """Tetos de criação (Beta 72): 3 ativas; ativas + waiting <= 10.

    A leitura rápida fora da transação é só atalho; a conferência que
    vale é a de dentro da transação escopada, junto do INSERT.
    Devolve (resposta, status) ou None.
    """
    # Beta 317 (latencia): as duas contagens fundidas numa SELECT so.
    counts = conn.execute(
        "SELECT COALESCE(SUM(CASE WHEN CAST(status AS TEXT) = 'active' "
        "AND (CAST(white_user AS TEXT) = ? OR CAST(black_user AS TEXT) = ?) THEN 1 ELSE 0 END), 0) AS active_n, "
        "COALESCE(SUM(CASE WHEN CAST(status AS TEXT) = 'waiting' "
        "AND (CAST(creator_user AS TEXT) = ? OR CAST(white_user AS TEXT) = ? OR CAST(black_user AS TEXT) = ?) THEN 1 ELSE 0 END), 0) AS waiting_n "
        "FROM games WHERE CAST(white_user AS TEXT) = ? OR CAST(black_user AS TEXT) = ? OR CAST(creator_user AS TEXT) = ?",
        (username, username, username, username, username, username, username, username)
    ).fetchone()
    active_count = counts['active_n']
    if active_count >= GAME_ACTIVE_GAMES_MAX:
        return jsonify({"error": "Conclua uma das suas partidas ativas antes de criar outra."}), 409
    waiting_count = counts['waiting_n']
    if active_count + waiting_count >= GAME_CREATION_PENDING_MAX:
        return jsonify({"error": "Você já tem desafios aguardando demais. Cancele um antes de criar outro."}), 409
    return None


def create_bot_game_record(username, *, bot_name, bot_number, bot_rating,
                           seal, classic_mode, classic_bot_number,
                           player_color, creator_color, time_initial,
                           time_increment, rated, white_time=None,
                           black_time=None):
    """Miolo único de criação de partida contra bot (rota e torneio).

    Recebe bot/cor/ritmo já validados pelo servidor — o cliente nunca
    manda rating, cor nem ritmo da partida de torneio. white_time/
    black_time permitem relógio assimétrico (Armagedom do torneio:
    brancas tempo cheio, pretas 60%, sem incremento). Devolve
    (payload, None) ou (None, (resposta, status)).
    """
    game_id = secrets.token_urlsafe(GAME_ID_TOKEN_BYTES)
    if player_color == 'white':
        white_user, black_user = username, bot_name
    else:
        white_user, black_user = bot_name, username
    board = chess.Board()
    history = []
    turn = 'w'
    status = 'active'
    created_winner = None
    created_reason = None
    last_move_time = time.time()
    created_white_time = float(time_initial if white_time is None else white_time)
    created_black_time = float(time_initial if black_time is None else black_time)

    if white_user == bot_name:
        # Beta 72: o primeiro lance do bot (até ~4 s de pensamento) é
        # calculado FORA da transação escopada. Motor ocupado vira 503
        # sem criar a partida; falha real mantém o fallback de lance
        # legal só para bot fraco (Beta 290).
        # Volta do juiz 348 (J1): devolve a conexão antes de pensar.
        release_request_db()
        bot_think_start = time.time()
        try:
            bot_uci, bot_think_ms = _validated_bot_result(board, _bot_move_strict(
                board, bot_rating,
                remaining_time=created_white_time if created_white_time > 0 else None))
        except EngineBusyError:
            return None, (jsonify({"error": "O motor de xadrez está temporariamente indisponível."}), 503)
        except Exception as _exc:
            if bot_rating >= 1320 or not _engine_unavailable(_exc):
                return None, (jsonify({"error": "O motor de xadrez está temporariamente indisponível."}), 503)
            bot_uci = random.choice(list(board.legal_moves)).uci()
            bot_think_ms = 0
        if bot_uci:
            # Beta 346 (juiz): estourou pensando na criação, o lance não
            # entra e a partida nasce encerrada por timeout.
            _created_left = None
            if created_white_time > 0:
                elapsed = _bot_clock_elapsed(bot_think_start, bot_think_ms)
                _created_left = created_white_time - elapsed
            if _created_left is not None and bot_clock_expired(_created_left):
                created_white_time = 0.0
                status = 'timeout'
                created_winner, created_reason = check_timeout_fide(
                    board, 'white')
            else:
                bot_move_obj = chess.Move.from_uci(bot_uci)
                san = board.san(bot_move_obj)
                board.push(bot_move_obj)
                if _created_left is not None:
                    created_white_time = _created_left + time_increment
                history.append({"uci": bot_uci, "san": san, "turn": 'w',
                                "white_time": round(created_white_time, GAME_HISTORY_CLOCK_DECIMALS),
                                "black_time": round(created_black_time, GAME_HISTORY_CLOCK_DECIMALS)})
                turn = 'b'
                last_move_time = time.time()

    with get_db() as conn:
        # Beta 61: trava por usuário; só o INSERT e a reconferência
        # dos tetos ficam dentro da transação.
        begin_scoped_transaction(conn, f"user-games:{username}")
        limit_error = _creation_limit_error(conn, username)
        if limit_error:
            return None, limit_error
        insert_game(conn, game_id=game_id, white_user=white_user,
                    black_user=black_user, creator_user=username,
                    creator_color=creator_color, game_type='bot',
                    time_initial=time_initial,
                    time_increment=time_increment,
                    white_time=created_white_time,
                    black_time=created_black_time,
                    last_move_time=last_move_time, fen=board.fen(),
                    history=json.dumps(history), turn=turn,
                    status=status, bot_number=bot_number,
                    bot_rating=bot_rating, bot_seal=seal,
                    classic_mode=classic_mode,
                    classic_bot_number=classic_bot_number,
                    rated=rated)
        if status == 'timeout':
            conn.execute(
                "UPDATE games SET winner = ?, termination_reason = ? "
                "WHERE CAST(id AS TEXT) = ?",
                (created_winner, created_reason, game_id))
    return {
        "game_id": game_id, "white_user": white_user,
        "black_user": black_user, "player_color": player_color,
        "fen": board.fen(), "history": history, "turn": turn,
        "status": status, "winner": created_winner,
        "termination_reason": created_reason,
        "white_time": created_white_time,
        "black_time": created_black_time,
    }, None


@game_bp.route('/game/create', methods=['POST'])
@rate_limit(max_requests=GAME_CREATE_RATE_LIMIT, window_seconds=GAME_RATE_WINDOW_SECONDS)
def game_create():
    """Cria partida contra bot ou PvP aguardando oponente e devolve o estado inicial. Acesso: bot
    aceita convidado ou logado; PvP exige logado com Google vinculado; ranqueado/Bermuda exige
    conta.
    """
    data = _json_dict(request.get_json(silent=True))  # Beta 95: corpo não-objeto não é 500
    username = session.get('username') or _guest_username()

    mode = data.get('mode', 'bot')
    color_choice = data.get('color', 'random')
    time_control = data.get('time_control', '180,2')
    bot_number = parse_request_integer(data, 'bot_number', 1)
    bot_rating = parse_request_integer(data, 'bot_rating', GAME_BOT_RATING_DEFAULT)
    rated_value = data.get('rated', True)

    if not isinstance(mode, str) or mode not in {'bot', 'pvp'}:
        return jsonify({"error": "Modo de partida inválido."}), 400
    if not isinstance(color_choice, str) or color_choice not in {'white', 'black', 'random'}:
        return jsonify({"error": "Cor inválida."}), 400
    # Beta 295: bot_number 0 = Stockfish generico da barrinha de
    # forca (so contra bot; bot nomeado sempre na forca dele).
    if bot_number is None or not 0 <= bot_number <= CLASSIC_BOT_NUMBER_MAX \
            or (bot_number == 0 and mode != 'bot'):
        return jsonify({"error": "Número do bot inválido."}), 400
    if bot_rating is None or not BOT_RATING_MIN <= bot_rating <= BOT_RATING_MAX:  # bots do modo Bermuda podem cair abaixo de 500
        return jsonify({"error": "Rating do bot deve estar entre 200 e 3000 Elo."}), 400
    if not isinstance(rated_value, bool):
        return jsonify({"error": "A opção de rating deve ser booleana."}), 400
    rated = int(rated_value)
    bermuda_value = data.get('bermuda', False)
    if not isinstance(bermuda_value, bool):
        return jsonify({"error": "A opção Bermuda deve ser booleana."}), 400
    if bermuda_value and mode == 'pvp':
        rated = 0  # partida Bermuda vale no rating Bermuda, nunca no rating Capybara Chess

    if mode == 'pvp':
        color_choice = 'random'  # online ninguém escolhe cor: sorteio sempre
        authenticated_username = session.get('username')
        if not authenticated_username:
            return jsonify({"error": "Para jogar online, conecte uma conta Google ao seu perfil.", "error_code": "google_required"}), 401
        with get_db() as conn:
            if not google_account_is_linked(conn, authenticated_username):
                return jsonify({"error": "Para jogar online, conecte uma conta Google ao seu perfil.", "error_code": "google_required"}), 403
        username = authenticated_username

    if time_control == 'random':
        # Beta 129 (500#176): sorteio filtrado pelo modo — '1800,30' e
        # 'custom' e Bermuda/classico recusava ~1/13 das criacoes (400).
        _pool = tuple(TIME_CONTROLS)
        _classic = data.get('classic_mode')
        if _classic in CLASSIC_MODES:
            _pool = tuple(tc for tc in _pool
                          if categorize_time_control(*parse_time_control(tc)) == _classic) or _pool
        elif bermuda_value:
            _pool = tuple(tc for tc in _pool
                          if categorize_time_control(*parse_time_control(tc)) in CLASSIC_MODES) or _pool
        time_control = random.choice(_pool)
    if not isinstance(time_control, str) or parse_time_control(time_control) is None:
        return jsonify({"error": "Controle de tempo inválido."}), 400
    # Beta 292 (regra do Gabriel): contra bot (inclui Bermuda) so
    # ritmo pronto; personalizado so no desafio por link (mode
    # pvp aqui) e no convite direto (blueprints/social.py).
    if mode == 'bot' and not is_preset_time_control(time_control):
        return jsonify({"error": "Controle de tempo inválido."}), 400

    if mode == 'pvp' and (rated or bermuda_value):
        authenticated_username = session.get('username')
        if not authenticated_username:
            return jsonify({"error": "Entre na sua conta antes do modo ranqueado."}), 401
        with get_db() as conn:
            # Beta 134 (300#36): so existencia da conta importa aqui.
            user = conn.execute(
                "SELECT 1 FROM users WHERE CAST(username AS TEXT) = ?",
                (authenticated_username,)
            ).fetchone()
        if not user:
            return jsonify({"error": "Entre na sua conta antes do modo ranqueado ou Bermuda."}), 403
    # Beta 134 (300#36): a consulta 'calibrated' do modo bot era descartada
    # (resultado nunca lido) e saiu; criar contra bot nao muda.

    time_initial, time_increment = (int(part) for part in time_control.split(',', 1))

    pvp_classic_mode = ''
    if mode == 'pvp' and bermuda_value:
        pvp_classic_mode = categorize_time_control(time_initial, time_increment)
        if pvp_classic_mode not in CLASSIC_MODES:
            return jsonify({"error": "Este ritmo não vale para o rating Bermuda. Use Bullet, Blitz ou Rápida."}), 400

    with get_db() as conn:
        limit_error = _creation_limit_error(conn, username)
    if limit_error:
        return limit_error

    if mode == 'bot':
        bot_names = OFFICIAL_BOT_NAMES  # Beta 138 (500#216/#217)
        bot_seals = BOT_SEAL_BY_NUMBER
        # Beta 72: classic_mode/language não-string (ex.: lista) viravam
        # 500 (language) ou str() estranho; agora é 400 tratável.
        classic_mode = data.get('classic_mode', '')
        if not isinstance(classic_mode, str):
            return jsonify({"error": "Adversário clássico inválido para este ritmo."}), 400
        classic_opponent = None
        # Volta 1 da 350: numero classico canonico da partida.
        # Oficial 1-11 = classico 31-41 (mesmo bot do torneio/serie);
        # catalogo Bermuda grava o proprio numero; 12/13 amistoso = 0.
        classic_bot_number = 0
        bonus_index = bot_number - GAME_BOT_BONUS_MIN_NUMBER
        if bot_number == 0:
            # Beta 295: barrinha de forca = Stockfish generico no Elo
            # escolhido, sem selo, sem Bermuda, sem identidade nomeada.
            bot_name = f"Bot: Stockfish {bot_rating}"
            seal = ''
            opponent_country = ''
            classic_mode = ''
        elif 0 <= bonus_index < len(CLASSIC_BONUS_BOTS) and not classic_mode:
            # Bots extras: podem ser desafiados na aba Bots, mas não calibram nem dão selo.
            bonus_name, bonus_rating = CLASSIC_BONUS_BOTS[bonus_index]
            # Beta 292: slider diferente do rating do bonus vira
            # personalizado (antes o slider era ignorado em silencio
            # e o bot jogava com a forca do catalogo, nao a escolhida).
            if bot_rating != bonus_rating:
                bot_name = f"Bot: Stockfish {bot_rating}"  # Beta 295: slider = Stockfish generico
                bot_number = 0
                seal = ''
                opponent_country = ''
            else:
                bot_name = f"Bot: {bonus_name}"
            seal = ''
            if bot_number:
                opponent_country = classic_bot_country(bot_number)
        elif classic_mode or bot_number > GAME_BOT_OFFICIAL_MAX_NUMBER:
            # Beta 130 (500#181): erro diz o que falta — bot 13-700 sem
            # classic_mode nao e "ritmo invalido", e bot do Bermuda que
            # so entra pelo catalogo classico do ritmo certo.
            if not classic_mode:
                return jsonify({"error": "Este bot é do modo Bermuda: escolha-o pelo catálogo clássico do ritmo."}), 400
            if classic_mode not in CLASSIC_MODES or categorize_time_control(time_initial, time_increment) != classic_mode:
                return jsonify({"error": "Adversário clássico inválido para este ritmo."}), 400
            name_language = data.get('language', 'pt')
            if not isinstance(name_language, str):
                return jsonify({"error": "Idioma inválido."}), 400
            name_column = f"name_{name_language}" if name_language in {'pt', 'en', 'es', 'fr'} else 'name_pt'
            with get_db() as conn:
                classic_opponent = conn.execute(
                    f"SELECT rating, {name_column} AS bot_name FROM classic_bots WHERE CAST(username AS TEXT) = ? AND CAST(mode AS TEXT) = ? AND CAST(bot_number AS INTEGER) = ?",
                    (username, classic_mode, bot_number)
                ).fetchone()
            if not classic_opponent:
                return jsonify({"error": "O bot clássico não pertence ao seu catálogo de rating."}), 404
            # Beta 105 (MELHORIAS_300 #24): rating do bot vinha do banco sem
            # faixa — 10^9 corrompido entrava na partida, na exibição e nas
            # missões. Mesma faixa validada para o valor do cliente (200–3000).
            bot_rating = clamp_bot_rating(classic_opponent['rating'], GAME_BOT_RATING_DEFAULT)
            # Beta 116: nome em BLOB gravava "Bot: b'...'" como identidade.
            classic_bot_name = _as_text(classic_opponent['bot_name']).strip()
            bot_name = f"Bot: {classic_bot_name or f'Clássico {bot_number}'}"
            # Beta 349: oficial pelo catalogo Bermuda (31-41) grava o
            # selo do oficial correspondente e conta titulo igual a
            # aba Bots; lenda/bonus seguem sem selo. bot_number e
            # classic_bot_number continuam o classico (rating Bermuda
            # intacto); a contagem aceita os dois numeros do mesmo bot.
            seal = CLASSIC_SEAL_BY_NUMBER.get(bot_number, '')
            classic_bot_number = bot_number
            opponent_country = classic_bot_country(bot_number)
        else:
            official_ratings = OFFICIAL_BOT_RATINGS  # Beta 138 (500#216)
            if bot_rating != official_ratings.get(bot_number):
                # Slider de força alterado: partida personalizada, sem selo nem identidade oficial.
                bot_name = f"Bot: Stockfish {bot_rating}"  # Beta 295: slider = Stockfish generico
                seal = ''
                bot_number = 0
                opponent_country = ''
            else:
                bot_name = f"Bot: {bot_names.get(bot_number, f'Capy_{bot_rating}')}"
                seal = bot_seals.get(bot_number, "C")
                opponent_country = OFFICIAL_BOT_COUNTRIES.get(bot_number, '')
                # Beta 294 (19:31): bot oficial vale rating Bermuda
                # do ritmo (10+5 = Rapidas) mesmo fora da aba Bermuda;
                # antes classic_mode vazio nao liquidava nada.
                # Volta 1 da 350: identidade canonica 1-11 -> 31-41
                # (antes gravava 1-11, a lenda de mesmo numero, e a
                # rivalidade trocava o oficial pela lenda);
                # Rafachess/Mendes (12/13) sao amistosos, sem
                # classic_mode e sem liquidar Bermuda.
                _mode = categorize_time_control(time_initial, time_increment)
                if bot_number <= 11 and _mode in CLASSIC_MODES:
                    classic_mode = _mode
                    classic_opponent = True
                    classic_bot_number = bot_number + 30

        assigned_color = color_choice
        if assigned_color == 'random':
            assigned_color = random.choice(['white', 'black'])

        # Miolo unico de criacao (create_bot_game_record): a rota e o
        # torneio contra bots chamam o mesmo caminho.
        created, create_error = create_bot_game_record(
            username, bot_name=bot_name, bot_number=bot_number,
            bot_rating=bot_rating, seal=seal,
            classic_mode=classic_mode if classic_opponent else '',
            classic_bot_number=classic_bot_number if classic_opponent else 0,
            player_color=assigned_color, creator_color=color_choice,
            time_initial=time_initial, time_increment=time_increment,
            rated=rated)
        if create_error:
            return create_error
        return jsonify({
            "success": True,
            "game_id": created["game_id"],
            "game_type": "bot",
            "time_initial": time_initial,
            "bot_number": bot_number,
            "bot_rating": bot_rating,
            "bot_strength_level": get_bot_strength_profile(bot_rating)['level'],
            "bot_seal": seal,
            "opponent_country": opponent_country,
            "classic_mode": classic_mode if classic_opponent else '',
            "white_user": created["white_user"],
            "black_user": created["black_user"],
            "player_color": assigned_color,
            "fen": created["fen"],
            "history": created["history"],
            "turn": created["turn"],
            "status": created["status"],
            "winner": created["winner"],
            "termination_reason": created["termination_reason"],
            "game_over": created["status"] != 'active',
            "white_time": created["white_time"],
            "black_time": created["black_time"],
            "time_increment": time_increment
        })

    # Beta 144 (300#36): no PvP a cor e sempre sorteada no join
    # (color_choice forcado 'random' acima), entao os lados nascem
    # vazios; os ramos white/black aqui eram inalcancaveis. O join
    # e o state continuam aceitando creator_color white/black de
    # linha legada/corrompida, como defesa.
    white_user = None
    black_user = None
    game_id = secrets.token_urlsafe(GAME_ID_TOKEN_BYTES)

    with get_db() as conn:
        begin_scoped_transaction(conn, f"user-games:{username}")
        limit_error = _creation_limit_error(conn, username)
        if limit_error:
            return limit_error
        # Beta 166 (300#41/#95): INSERT unico; fen/history/turn sao os
        # padroes do helper (INITIAL_FEN/'[]'/'w'), como antes.
        insert_game(conn, game_id=game_id, white_user=white_user,
                    black_user=black_user, creator_user=username,
                    creator_color=color_choice, game_type='pvp',
                    time_initial=time_initial, time_increment=time_increment,
                    white_time=float(time_initial),
                    black_time=float(time_initial), last_move_time=None,
                    status='waiting', rated=rated,
                    classic_mode=pvp_classic_mode)
        if pvp_classic_mode:
            ensure_bermuda_profiles(conn, username, CLASSIC_MODES)

    challenge_url = f"{request.host_url}?join={game_id}"
    return jsonify({
        "success": True,
        "game_id": game_id,
        "status": "waiting",
        "creator": username,
        "color_choice": color_choice,
        "challenge_url": challenge_url,
        "rating_kind": "ranked" if rated else ("bermuda" if pvp_classic_mode else "friendly")
    })

@game_bp.route('/game/<game_id>/join', methods=['POST'])
@rate_limit(max_requests=GAME_JOIN_RATE_LIMIT, window_seconds=GAME_RATE_WINDOW_SECONDS)
def game_join(game_id):

    """Entra numa partida aguardando ou volta como jogador/espectador. Acesso: participante/criador
    sempre; entrar em PvP exige logado com Google; espectador de partida ativa exige logado
    (anonimo recebe 404).
    """
    with get_db() as conn:
        begin_scoped_transaction(conn, f"game:{game_id}")
        row = conn.execute("SELECT id, white_user, black_user, creator_user, creator_color, status, rated, game_type, classic_mode, created_at FROM games WHERE CAST(id AS TEXT) = ?", (game_id,)).fetchone()
        if not row:
            return jsonify({"error": "Partida não encontrada."}), 404
        white_user = _as_text(row['white_user'])  # Beta 102: participante em BLOB não casava
        black_user = _as_text(row['black_user'])
        creator_user = _as_text(row['creator_user'])
        creator_color = _as_text(row['creator_color'])
        status = _as_text(row['status'])  # Beta 102: status em BLOB não casava 'active'/'waiting'
        # Beta 140 (500#145, parcial): o ator resolve ANTES de qualquer
        # resposta que revele a partida. Nao-participante em partida
        # encerrada/abortada ou contra bot ativa recebe o mesmo 404 de
        # partida inexistente (antes: 400/403 confirmavam que o id
        # existia e o estado dele). Participante/criador mantem as
        # respostas de sempre; PvP ativa segue aberta a espectador e
        # desafio expirado segue 410 para quem tem o link.
        actor = resolve_game_actor(conn, game_id, row)
        is_participant = bool(actor) and actor in (white_user, black_user, creator_user)
        # Beta 159 (500#142/#145, decisao de Gabriel): espectador
        # livre em partida ativa — terceiro logado entra como
        # espectador em PvP e em bot; encerrada/abortada segue o
        # mesmo 404 de inexistente para terceiro (replay e a rota
        # propria), e 'waiting' segue sendo aceite de desafio.
        if not is_participant and status not in ('waiting', 'active'):
            return jsonify({"error": "Partida não encontrada."}), 404
        if status == 'waiting':
            expired = conn.execute(
                "SELECT 1 FROM games WHERE CAST(id AS TEXT) = ? AND julianday(CAST(created_at AS TEXT)) < julianday('now', '-1 day')", (game_id,)
            ).fetchone()
            if expired:
                # Beta 140: sem ator (sem conta e sem cookie de
                # convidado) ninguem escreve no banco so por sondar o
                # link; o 410 e o mesmo e a limpeza periodica aborta o
                # desafio. Convidado com cookie e conta logada escrevem
                # como antes.
                if actor:
                    conn.execute("UPDATE games SET status = 'aborted', winner = 'aborted', termination_reason = 'Desafio expirado.' WHERE CAST(id AS TEXT) = ? AND CAST(status AS TEXT) = 'waiting'", (game_id,))
                return jsonify({"error": "Este desafio expirou. Crie um novo link."}), 410
        authenticated_username = session.get('username')
        # Beta 159: assistir nao e jogar — espectador de partida
        # ativa so precisa estar logado, sem Google vinculado. O
        # Google segue exigido de quem entra para JOGAR (waiting).
        if status == 'active' and not is_participant:
            if not authenticated_username:
                # Anonimo recebe o mesmo 404 de partida inexistente
                # (500#145): assistir exige conta, sem virar oraculo
                # de existencia para quem nao esta logado.
                return jsonify({"error": "Partida não encontrada."}), 404
            return jsonify({"success": True, "already_joined": True,
                            "player_color": "spectator"})
        if _as_text(row['game_type']) == 'pvp':  # Beta 100
            if not authenticated_username:
                return jsonify({"error": "Para jogar online, conecte uma conta Google ao seu perfil.", "error_code": "google_required"}), 401
            if not google_account_is_linked(conn, authenticated_username):
                return jsonify({"error": "Para jogar online, conecte uma conta Google ao seu perfil.", "error_code": "google_required"}), 403
        username = actor or _guest_username()
        if _safe_int(row['rated'], 0) or (_as_text(row['game_type']) == 'pvp' and _as_text(row['classic_mode'])):  # Beta 89: rated texto saneado; Beta 100: textos decodificados
            # Beta 144 (300#36): so existencia importa aqui.
            user = conn.execute("SELECT 1 FROM users WHERE CAST(username AS TEXT) = ?", (username,)).fetchone()
            if not user:
                return jsonify({"error": "Entre na sua conta antes de entrar em uma partida ranqueada ou Bermuda."}), 403

        # Beta 159: o bloqueio de terceiro em bot ativa (Beta 104)
        # caiu com o espectador livre — terceiro ja retornou como
        # espectador acima; aqui so participante/criador.
        if status == 'active':
            player_color = 'white' if white_user == username else ('black' if black_user == username else 'spectator')
            return jsonify({"success": True, "already_joined": True, "player_color": player_color})

        if status != 'waiting':
            return jsonify({"error": "Esta partida já terminou ou foi cancelada."}), 400

        # Beta 121: desafio 'waiting' com criador vazio, 'Bot:' ou conta
        # inexistente nao ativa (criava partida contra fantasma/bot).
        if status == 'waiting' and (not creator_user.strip()
                                    or creator_user.startswith('Bot:')
                                    or (not creator_user.startswith('Convidado_')
                                        and not conn.execute(
                                            "SELECT 1 FROM users WHERE CAST(username AS TEXT) = ?",
                                            (creator_user,)).fetchone())):
            return jsonify({"error": "Este desafio não é mais válido. Crie um novo link."}), 409

        # Beta 342 (funcao banimento M1): criador banido nao ativa
        # desafio, mesmo se o ban nao fechou o waiting (linha antiga
        # ou corrida). Mesmo 409 generico, sem revelar o ban.
        if status == 'waiting' and username != creator_user:
            _creator_row = conn.execute(
                "SELECT username, is_banned, ban_reason, ban_expires_at "
                "FROM users WHERE CAST(username AS TEXT) = ?",
                (creator_user,)).fetchone()
            if _creator_row and resolve_user_ban_status(conn, _creator_row)[0]:
                return jsonify({"error": "Este desafio não é mais válido. Crie um novo link."}), 409

        # Beta 129 (500#153): criador PvP tambem precisa existir com
        # Google vinculado no join (desvinculou/apagou/convidado legado
        # nao ativa partida online contra fantasma).
        if _as_text(row['game_type']) == 'pvp' and username != creator_user and \
                not google_account_is_linked(conn, creator_user):
            return jsonify({"error": "Este desafio não é mais válido. Crie um novo link."}), 409

        if username == creator_user:
            return jsonify({"success": True, "waiting": True, "waiting_creator": True, "player_color": creator_color if creator_color in ('white', 'black') else None})  # Beta 132 (500#179)

        # Beta 289 (500#141, decisao registrada): o link de desafio e
        # bearer de proposito — compartilhar o link E o produto
        # (destinatario/aprovacao matariam o fluxo de mandar o link
        # p/ um amigo). O que protege: id com 96 bits de entropia,
        # validade de 1 dia com limpeza dos vencidos, cancelamento
        # pelo criador, Google vinculado p/ jogar e, agora, o
        # bloqueio social: quem bloqueou/foi bloqueado pelo criador
        # nao entra pelo link (mesmo 409 generico de desafio
        # invalido, sem revelar o bloqueio), igual ao desafio direto.
        if block_between(conn, creator_user, username):
            return jsonify({"error": "Este desafio não é mais válido. Crie um novo link."}), 409

        # Beta 102 (MELHORIAS_300 #13): perfis Bermuda só depois de validar
        # status/participante — antes, join recusado (ativa/terminada/409)
        # já criava perfis à toa. O criador já é garantido na criação.
        if _as_text(row['classic_mode']) and _as_text(row['game_type']) == 'pvp':
            ensure_bermuda_profiles(conn, username, CLASSIC_MODES)

        # Beta 62 (bug profundo): o join por link era o único caminho PvP
        # que ativava a partida sem conferir partida ativa dos dois
        # jogadores (direto, clube e revanche já recusavam com 409).
        # Quem já estava em outra partida ativa entrava na segunda pelo
        # link e ficava com duas ativas ao mesmo tempo. A conferência roda
        # dentro da trava por jogo, antes do UPDATE que ativa a partida;
        # recusada, a partida continua 'waiting' para entrar depois.
        # Beta 68: a conferência acima só enxerga o commitado; outro
        # caminho (fila, direto, clube, revanche) criando partida ativa
        # para um dos dois AO MESMO TEMPO passava junto. A trava comum
        # do par (user-games dos dois) serializa todas as ativações.
        if creator_user:
            lock_user_games_pair(conn, username, creator_user)
        active = conn.execute(
            "SELECT 1 FROM games WHERE CAST(status AS TEXT) = 'active' AND (CAST(white_user AS TEXT) IN (?, ?) OR CAST(black_user AS TEXT) IN (?, ?)) LIMIT 1",
            (username, creator_user, username, creator_user)
        ).fetchone()
        if active:
            return jsonify({"error": "Um dos jogadores já está em uma partida ativa.", "error_code": "active_game"}), 409

        if creator_color == 'white':
            white_user = creator_user
            black_user = username
        elif creator_color == 'black':
            black_user = creator_user
            white_user = username
        else:
            if random.random() < GAME_COLOR_RANDOM_PROBABILITY:
                white_user = creator_user
                black_user = username
            else:
                white_user = username
                black_user = creator_user

        now = time.time()
        # Beta 102: CAST(status AS TEXT) casa 'waiting' gravado em BLOB
        joined = conn.execute("""
            UPDATE games SET white_user = ?, black_user = ?, status = 'active', last_move_time = ?, updated_at = CURRENT_TIMESTAMP
            WHERE CAST(id AS TEXT) = ? AND CAST(status AS TEXT) = 'waiting'
        """, (white_user, black_user, now, game_id))
        if joined.rowcount < 1:
            return jsonify({"error": "Esta partida não está mais aguardando jogador."}), 409

    my_color = 'white' if white_user == username else 'black'
    return jsonify({
        "success": True,
        "game_id": game_id,
        "white_user": white_user,
        "black_user": black_user,
        "player_color": my_color,
        "status": "active"
    })

# Beta 164 (300#11): espera minima dos DOIS lados antes de um
# pareamento consentido com outro ritmo poder acontecer.
CROSS_TIME_CONTROL_MIN_WAIT_SECONDS = 10


# Beta 308 (latencia): ultimo instante (time.time) da canonizacao
# feita pelo poll da fila; o join sempre canoniza na hora.
_last_poll_canonicalize_at = 0.0


def _canonicalize_waiting_queue_time_controls(conn, throttle_seconds=0):
    """Beta 127/164: vagas 'waiting' legadas com zeros a esquerda
    ('060,00') viram a forma canonica ('60,0'), senao o mesmo ritmo
    nunca casa na comparacao de string do pareamento. A fila e
    pequena; so escreve quando acha forma legada.
    Beta 308: com throttle_seconds>0 (so o poll de status, a cada
    ~2 s), a varredura roda no maximo 1x por janela por processo —
    vaga nova sempre nasce canonica pelo join (que chama sem
    throttle e canoniza na hora), entao forma legada so pode ser
    corrupcao manual/legado pre-Beta 127, e a janela de frescor da
    fila (90-120 s) absorve a espera de ate 60 s. Sem throttle, o
    comportamento e o de sempre."""
    global _last_poll_canonicalize_at
    if throttle_seconds > 0:
        agora = time.time()
        if agora - _last_poll_canonicalize_at < throttle_seconds:
            return
        _last_poll_canonicalize_at = agora
    for legacy in conn.execute(
            "SELECT DISTINCT CAST(time_control AS TEXT) AS tc FROM ranked_queue "
            "WHERE CAST(status AS TEXT) = 'waiting'").fetchall():
        canonical = canonical_time_control(_as_text(legacy['tc']))
        if canonical and canonical != _as_text(legacy['tc']):
            conn.execute(
                "UPDATE ranked_queue SET time_control = ? "
                "WHERE CAST(status AS TEXT) = 'waiting' "
                "AND CAST(time_control AS TEXT) = ?",
                (canonical, _as_text(legacy['tc'])))


def _insert_ranked_queue_waiting(conn, username, rating, minimum_rating,
                                 maximum_rating, time_control,
                                 allow_other_time_control):
    """Beta 165 (300#40): unico INSERT da vaga 'waiting' da fila.

    Antes o mesmo INSERT vivia copiado nos tres desfechos do join
    (sem candidato, par ocupado e reivindicacao perdida) e qualquer
    coluna nova precisava entrar nas tres copias. Contrato: vaga
    nova sempre 'waiting', sem partida, queued_at/heartbeat agora;
    consentimento de outro ritmo so grava 1 se for o booleano True
    (fail-closed, como na entrada do join). Nao apaga vaga anterior:
    quem chama ja decidiu o desfecho dentro da sua transacao.
    """
    return conn.execute("""
        INSERT INTO ranked_queue (
            username, rating, min_rating, max_rating, time_control, status, game_id, queued_at, heartbeat_at,
            allow_other_time_control
        ) VALUES (?, ?, ?, ?, ?, 'waiting', NULL, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP, ?)
    """, (username, rating, minimum_rating, maximum_rating, time_control,
          1 if allow_other_time_control is True else 0))


def _find_ranked_queue_candidate(conn, username, time_control,
                                 minimum_rating, maximum_rating, rating,
                                 allow_cross_time_control=False,
                                 order_by_wait_only=False,
                                 my_queued_seconds=None):
    """Beta 165 (300#40): unica consulta de candidato da fila.

    Join e poll (rematch) tinham a mesma consulta copiada e ja
    divergindo; agora as guardas vivem so aqui: vaga 'waiting' de
    outro jogador, sem bloqueio social entre os dois (Ciclo 11),
    conta com Google (Beta 121), presenca fresca
    (-120s..+5s), heartbeat fresco (-90s..+5s) e candidato fora de
    partida PvP ativa. Rating/faixa (CAST em rating/min/max p/
    texto/BLOB nao travar o pareamento, Beta 91/92):
    - ritmo exato: como sempre, rating da vaga dentro da faixa de
      quem busca E faixa do candidato incluindo quem busca;
    - Ciclo 5, cruzado: compara os ratings DA CLASSE DO RITMO
      JOGADO (ritmo de quem espera ha mais tempo, empate = do
      candidato, igual ao rematch), relidos de online_profiles dos
      dois (sem perfil, espelho users.rating, como a liquidacao),
      com os mesmos offsets de faixa dos dois lados (min 0/max teto
      = aberto). Antes comparava rating de classes diferentes e
      pareava, p.ex., rapid 400 x rapid 2000 com faixas +-100.
    - allow_cross_time_control: so o poll passa True, e so quando
      quem polla consentiu e ja esperou o minimo (Beta 164); o
      candidato ainda precisa ter consentido (inteiro 1, sem CAST
      que promova texto/BLOB) e esperado o minimo. No join e
      sempre False: so o ritmo exato pareia na entrada.
    - order_by_wait_only: join com faixa aberta ordena so pela
      espera; nos demais casos, ritmo exato antes do cruzado,
      rating mais proximo (na classe jogada, no cruzado) e espera.
    Devolve a linha do melhor candidato ou None; nao reivindica
    vaga nem cria partida (isso segue com trava/guarda de cada
    chamador, na transacao dele). Segue 1 SQL.
    """
    # Fragmentos fixos; nenhum dado do cliente entra no texto do
    # SQL, so nos parametros (constantes inteiras do modulo a parte).
    _qsec = ("CAST((julianday('now') - julianday("
             "CAST(q.queued_at AS TEXT))) * 86400 AS INTEGER)")
    _cand_class = (
        "CASE CAST(q.time_control AS TEXT) "
        "WHEN '60,0' THEN 'bullet' WHEN '60,1' THEN 'bullet' "
        "WHEN '120,0' THEN 'bullet' WHEN '120,1' THEN 'bullet' "
        "WHEN '600,0' THEN 'rapid' WHEN '600,3' THEN 'rapid' "
        "WHEN '600,5' THEN 'rapid' WHEN '900,10' THEN 'rapid' "
        "WHEN '1800,0' THEN 'rapid' ELSE 'blitz' END")
    # Ritmo jogado: o meu se espero mais, senao o do candidato
    # (mesma regra do rematch; sem espera conhecida, o do candidato).
    _played_mode = f"(CASE WHEN ? > {_qsec} THEN ? ELSE {_cand_class} END)"
    _my_class = (online_class_mode(*TIME_CONTROLS[time_control])
                 if time_control in TIME_CONTROLS else 'blitz')
    _my_wait = my_queued_seconds if isinstance(
        my_queued_seconds, (int, float)) else -1

    def _played_rating(profile_col, mirror_col):
        # online_profile_rating + clamp do join em SQL: sem perfil/
        # perfil 0-lixo-gigante cai no espelho saneado; fora da faixa
        # plausivel clampa 100..10000.
        return (
            f"CASE WHEN {profile_col} IS NULL "
            f"OR CAST({profile_col} AS INTEGER) = 0 "
            f"OR CAST({profile_col} AS INTEGER) > 1000000000000000 "
            f"OR CAST({profile_col} AS INTEGER) < -1000000000000000 "
            f"THEN CASE WHEN {mirror_col} IS NULL "
            f"OR CAST({mirror_col} AS INTEGER) = 0 "
            f"OR CAST({mirror_col} AS INTEGER) > 1000000000000000 "
            f"OR CAST({mirror_col} AS INTEGER) < -1000000000000000 "
            f"THEN {NEW_ACCOUNT_RATING} "
            f"WHEN CAST({mirror_col} AS INTEGER) "
            f"< {GAME_RATING_PLAUSIBLE_MIN} "
            f"THEN {GAME_RATING_PLAUSIBLE_MIN} "
            f"WHEN CAST({mirror_col} AS INTEGER) "
            f"> {GAME_RATING_PLAUSIBLE_MAX} "
            f"THEN {GAME_RATING_PLAUSIBLE_MAX} "
            f"ELSE CAST({mirror_col} AS INTEGER) END "
            f"WHEN CAST({profile_col} AS INTEGER) "
            f"< {GAME_RATING_PLAUSIBLE_MIN} "
            f"THEN {GAME_RATING_PLAUSIBLE_MIN} "
            f"WHEN CAST({profile_col} AS INTEGER) "
            f"> {GAME_RATING_PLAUSIBLE_MAX} "
            f"THEN {GAME_RATING_PLAUSIBLE_MAX} "
            f"ELSE CAST({profile_col} AS INTEGER) END")

    # Ciclo 10: (queued_at IS NULL) DESC = NULL primeiro, a ordem
    # do SQLite no ASC; sem o termo o PG punha NULL por ultimo.
    order_by = (
        "(queued_at IS NULL) DESC, queued_at ASC"
        if order_by_wait_only
        else "is_exact DESC, "
             "CASE WHEN is_exact = 1 "
             "THEN ABS(CAST(rating AS INTEGER) - ?) "
             "ELSE ABS(cand_played - my_played) END, "
             "(queued_at IS NULL) DESC, queued_at ASC")
    # Beta 289 (500#120): vaga legada com ritmo personalizado (gravada
    # antes da regra) nao pareia nem pelo cruzado; expira pelo heartbeat.
    params = [
        # is_exact
        time_control,
        # perfil do candidato na classe jogada
        _my_wait, _my_class,
        # meu perfil na classe jogada + meu espelho
        username, _my_wait, _my_class, username,
        # base: outro jogador, ritmos prontos, exato ou cruzado
        username, *TIME_CONTROLS, time_control,
        1 if allow_cross_time_control is True else 0,
        CROSS_TIME_CONTROL_MIN_WAIT_SECONDS,
        # Ciclo 11: bloqueio social nos dois sentidos (NOT EXISTS)
        username, username,
        # exato: faixa dos dois lados como sempre
        minimum_rating, maximum_rating, rating, rating,
        # cruzado: meus offsets sobre a diferenca na classe jogada
        minimum_rating, minimum_rating, rating,
        maximum_rating, maximum_rating, rating,
    ]
    if not order_by_wait_only:
        params.append(rating)
    return conn.execute(f"""
        SELECT username, rating, queued_at, time_control, queued_seconds
        FROM (
          SELECT username, rating, queued_at, time_control,
                 queued_seconds, is_exact, min_rating, max_rating,
                 {_played_rating('cand_profile', 'cand_mirror')}
                     AS cand_played,
                 {_played_rating('my_profile', 'my_mirror')}
                     AS my_played
          FROM (
            SELECT q.username AS username, q.rating AS rating,
                   q.queued_at AS queued_at,
                   q.time_control AS time_control,
                   q.min_rating AS min_rating,
                   q.max_rating AS max_rating,
                   {_qsec} AS queued_seconds,
                   CASE WHEN CAST(q.time_control AS TEXT) = ?
                        THEN 1 ELSE 0 END AS is_exact,
                   (SELECT rating FROM online_profiles
                    WHERE CAST(username AS TEXT)
                          = CAST(q.username AS TEXT)
                      AND CAST(mode AS TEXT) = {_played_mode})
                       AS cand_profile,
                   u.rating AS cand_mirror,
                   (SELECT rating FROM online_profiles
                    WHERE CAST(username AS TEXT) = ?
                      AND CAST(mode AS TEXT) = {_played_mode})
                       AS my_profile,
                   (SELECT rating FROM users
                    WHERE CAST(username AS TEXT) = ?) AS my_mirror
            FROM ranked_queue q
            JOIN users u
              ON CAST(u.username AS TEXT) = CAST(q.username AS TEXT)
            JOIN user_presence p
              ON CAST(p.username AS TEXT) = CAST(q.username AS TEXT)
            WHERE CAST(q.status AS TEXT) = 'waiting'
              AND CAST(q.username AS TEXT) != ?
              AND CAST(q.time_control AS TEXT)
                  IN ({','.join('?' for _tc in TIME_CONTROLS)})
              AND (CAST(q.time_control AS TEXT) = ?
                   OR (? = 1 AND q.allow_other_time_control = 1
                       AND (julianday('now') - julianday(
                                CAST(q.queued_at AS TEXT)))
                           * 86400 >= ?))
              AND TRIM(COALESCE(CAST(u.google_sub AS TEXT), '')) != ''
              -- Beta 342 (frente banimento): candidato banido nao
              -- pareia; ban expirado volta a parear (mesma regra
              -- da listagem da 343, sem parametro novo).
              AND (TRIM(CAST(u.is_banned AS TEXT)) != '1'
                   OR (julianday(CAST(u.ban_expires_at AS TEXT)) IS NOT NULL
                       AND julianday(CAST(u.ban_expires_at AS TEXT)) <= julianday('now')))
              AND julianday(CAST(p.last_seen_at AS TEXT))
                  >= julianday('now', '-120 seconds')
              AND julianday(CAST(p.last_seen_at AS TEXT))
                  <= julianday('now', '+5 seconds')
              AND julianday(COALESCE(
                      CAST(q.heartbeat_at AS TEXT),
                      CAST(q.queued_at AS TEXT)))
                  >= julianday('now', '-90 seconds')
              AND julianday(COALESCE(
                      CAST(q.heartbeat_at AS TEXT),
                      CAST(q.queued_at AS TEXT)))
                  <= julianday('now', '+5 seconds')
              AND NOT EXISTS (
                  -- Ciclo 11 (adversarial P2): fila ranqueada era o
                  -- unico caminho PvP sem a guarda de bloqueio —
                  -- pareava valendo rating com quem o jogador
                  -- bloqueou (e com quem o bloqueou). CAST casa
                  -- linha legada em BLOB, como o resto da consulta.
                  SELECT 1 FROM user_blocks b
                  WHERE (CAST(b.blocker AS TEXT) = CAST(? AS TEXT)
                         AND CAST(b.blocked AS TEXT)
                             = CAST(q.username AS TEXT))
                     OR (CAST(b.blocker AS TEXT)
                             = CAST(q.username AS TEXT)
                         AND CAST(b.blocked AS TEXT)
                             = CAST(? AS TEXT)))
              AND NOT EXISTS (
                  SELECT 1 FROM games g
                  WHERE CAST(g.status AS TEXT) = 'active'
                    AND CAST(g.game_type AS TEXT) = 'pvp'
                    AND (CAST(g.white_user AS TEXT)
                             = CAST(q.username AS TEXT)
                         OR CAST(g.black_user AS TEXT)
                             = CAST(q.username AS TEXT)))
          ) AS _queue_base
        ) AS _queue_played
        WHERE (is_exact = 1
               AND CAST(rating AS INTEGER) BETWEEN ? AND ?
               AND CAST(min_rating AS INTEGER) <= ?
               AND CAST(max_rating AS INTEGER) >= ?)
           OR (is_exact = 0
               AND (? = 0 OR cand_played - my_played >= ? - ?)
               AND (? >= {GAME_RANKED_MAX_RATING_CAP}
                    OR cand_played - my_played <= ? - ?)
               AND (CAST(min_rating AS INTEGER) <= 0
                    OR my_played - cand_played
                       >= CAST(min_rating AS INTEGER)
                          - CAST(rating AS INTEGER))
               AND (CAST(max_rating AS INTEGER)
                        >= {GAME_RANKED_MAX_RATING_CAP}
                    OR my_played - cand_played
                       <= CAST(max_rating AS INTEGER)
                          - CAST(rating AS INTEGER)))
        ORDER BY {order_by}
        LIMIT 1
    """, params).fetchone()


@game_bp.route('/matchmaking/ranked/join', methods=['POST'])
@rate_limit(max_requests=GAME_RANKED_QUEUE_JOIN_RATE_LIMIT, window_seconds=GAME_RATE_WINDOW_SECONDS)
def ranked_queue_join():
    """Entra na fila ranqueada (ou ja pareia) no ritmo escolhido. Acesso: logado com Google
    vinculado.
    """
    username = session.get('username')
    if not username:
        return jsonify({"error": "Entre na sua conta para buscar uma partida ranqueada."}), 401

    data = _json_dict(request.get_json(silent=True))  # Beta 95: corpo não-objeto não é 500
    # Beta 127 (500#177): canoniza ja na entrada ('060,00' vira '60,0'),
    # senao a vaga gravada nunca casa com quem entrou na forma normal.
    time_control = canonical_time_control(
        _text_field(data.get('time_control', DEFAULT_TIME_CONTROL)))
    if time_control is None or time_control not in TIME_CONTROLS:
        # Beta 289 (500#120): ritmo personalizado nao entra na fila
        # ranqueada (ver constante acima); mesma recusa generica de
        # ritmo invalido, sem mensagem nova para traduzir.
        return jsonify({"error": "Controle de tempo inválido."}), 400
    # Beta 164 (300#11): parear com OUTRO ritmo exige consentimento
    # explicito dos dois lados (antes, apos 10 s de espera, o poll
    # pareava com qualquer ritmo sem avisar). So o booleano true
    # consente; ausente/1/"true"/lixo = so o ritmo escolhido
    # (fail-closed, cliente antigo nunca consente sem saber).
    allow_other_time_control = data.get('allow_other_time_control') is True
    # Ciclo 5: resignar PvP ativo ao entrar na fila exige confirmacao
    # explicita do cliente (so o booleano true; ausente/1/"true" =
    # nao confirmou, fail-closed igual ao consentimento cruzado).
    # Contrato p/ o front: sem confirmacao e com PvP ativo, 409
    # {error_code: 'active_pvp_confirmation_required',
    #  requires_confirmation: true,
    #  confirm_field: 'confirm_resign_active_pvp', active_game_id}
    # sem resignar nem entrar na fila; front confirma ("isso desiste
    # da partida atual") e reenvia o mesmo join com
    # confirm_resign_active_pvp: true. Bot/espera seguem abortando
    # em silencio, sem confirmacao.
    confirm_resign_active_pvp = \
        data.get('confirm_resign_active_pvp') is True

    min_offset = parse_bounded_integer(data.get('min_offset', GAME_RANKED_MIN_OFFSET_DEFAULT), GAME_RANKED_MIN_OFFSET_FLOOR, GAME_RANKED_MIN_OFFSET_CEILING)
    max_offset = parse_bounded_integer(data.get('max_offset', GAME_RANKED_MAX_OFFSET_DEFAULT), GAME_RANKED_MAX_OFFSET_FLOOR, GAME_RANKED_MAX_OFFSET_CEILING)
    # Beta 141 (500#119): a faixa precisa incluir o proprio rating
    # (offset 0). Faixa so acima (min_offset > 0) pescava apenas
    # adversario mais forte para farmar rating; so abaixo
    # (max_offset < 0), apenas mais fraco. Mesma recusa de faixa
    # invertida, sem revelar qual regra barrou.
    if min_offset is None or max_offset is None or max_offset < min_offset \
            or min_offset > 0 or max_offset < 0:
        return jsonify({"error": "Faixa de rating inválida."}), 400
    # Alem do limiar aberto (GAME_RANKED_OPEN_OFFSET_THRESHOLD) = sem teto.
    open_below = min_offset <= -GAME_RANKED_OPEN_OFFSET_THRESHOLD
    open_above = max_offset >= GAME_RANKED_OPEN_OFFSET_THRESHOLD

    with get_db() as conn:
        # Beta 289 (500#174): sem BEGIN IMMEDIATE global — no Postgres
        # ele virava advisory lock unico e TODOS os joins (e qualquer
        # escrita global) serializavam atras de um join so. O escopo
        # e o proprio jogador (double-join do mesmo usuario segue
        # serializado); a seguranca do pareamento nao dependia da
        # trava global: claim da vaga do adversario e UPDATE guardado
        # por status, a conferencia de partida ativa roda sob a trava
        # do par (lock_user_games_pair, ordem de nome) e a desistencia
        # automatica liquida com guardas de status/last_move_time.
        # No SQLite begin_scoped_transaction ainda e BEGIN IMMEDIATE
        # (trava de escrita inerente do banco), sem mudanca la.
        begin_scoped_transaction(conn, f"ranked-join:{username}")
        user = conn.execute(
            "SELECT rating, google_sub FROM users WHERE CAST(username AS TEXT) = ?",  # Beta 144 (300#36)
            (username,)
        ).fetchone()
        if not user:
            return jsonify({"error": "Conta não encontrada."}), 404
        # Beta 79: rating NULL/texto (dado corrompido) quebrava a aritmética
        # da faixa e os INSERTs da fila com 500 — saneia como nas liquidações
        # da Beta 78 (a cura de boot em core/db.py cobre o NULL daqui em diante).
        # Beta 120: rating fora da faixa humana (negativo ou gigante
        # corrompido) distorcia faixa/pareamento e era gravado na fila;
        # clamp 100..10000 com padrão 400, como nas liquidações.
        user_rating = max(GAME_RATING_PLAUSIBLE_MIN, min(GAME_RATING_PLAUSIBLE_MAX, _safe_int(user['rating'], NEW_ACCOUNT_RATING) or NEW_ACCOUNT_RATING))
        # Ciclo 2: fila pareia pelo rating DA CLASSE do ritmo escolhido
        # (antes: espelho da ultima classe jogada; liquidava por classe).
        _queue_mode = online_class_mode(*TIME_CONTROLS[time_control])
        user_rating, _queue_calib = online_profile_rating(
            conn, username, _queue_mode, user_rating)
        user_rating = max(GAME_RATING_PLAUSIBLE_MIN, min(GAME_RATING_PLAUSIBLE_MAX, user_rating))
        # Beta 120: google_sub em branco ('   ') é truthy e passava como
        # vínculo; usa o helper oficial (CAST/vazio) e ainda exige texto
        # não-branco na linha já lida.
        if not google_account_is_linked(conn, username) or not _as_text(user['google_sub']).strip():
            return jsonify({"error": "Para jogar online, conecte uma conta Google ao seu perfil.", "error_code": "google_required"}), 403

        # Ciclo 5: PvP ativo nao resigna sem confirmacao explicita
        # (contrato no topo da rota). Recusa ANTES de qualquer
        # limpeza/escrita: partida intacta, fora da fila. Bot e
        # partida em espera nao entram aqui (abortam em silencio).
        if not confirm_resign_active_pvp:
            _active_pvp = conn.execute(
                "SELECT id FROM games WHERE CAST(status AS TEXT) = 'active' "
                "AND CAST(game_type AS TEXT) = 'pvp' "
                "AND (CAST(white_user AS TEXT) = ? "
                "OR CAST(black_user AS TEXT) = ?) "
                "ORDER BY (CAST(created_at AS TEXT) IS NULL) DESC, "  # Ciclo 10: NULL primeiro (SQLite)
                "CAST(created_at AS TEXT) ASC, "
                "CAST(id AS TEXT) ASC LIMIT 1",
                (username, username)).fetchone()
            if _active_pvp:
                return jsonify({
                    "error": "Você tem uma partida ativa. Entrar na "
                             "fila desiste dela.",
                    "error_code": "active_pvp_confirmation_required",
                    "requires_confirmation": True,
                    "confirm_field": "confirm_resign_active_pvp",
                    "active_game_id": _as_text(_active_pvp['id']),
                }), 409

        # Entrar no online encerra automaticamente qualquer partida anterior
        # (confirmado acima se PvP ativo; bot/espera aborta em silencio).
        # (bot/Bermuda aborta; PvP conta como desistência de quem entrou na fila).
        # Beta 72: LIMIT na carga das partidas anteriores (tetos de
        # criação já limitam, mas dado legado não pode virar varredura).
        # Beta 104 (MELHORIAS_300 #12): o LIMIT 20 sem ORDER BY deixava
        # partidas legadas vivas (sem as 20 primeiras da varredura) e o
        # jogador entrava na fila com jogo ativo. Processa em lotes das
        # mais antigas primeiro ate nao restar nenhuma (teto de 10 lotes
        # = 200 partidas por entrada na fila, contra varredura sem fim).
        for _legacy_batch in range(GAME_LEGACY_CLEANUP_BATCHES_MAX):
            active_games = conn.execute(f"""
                SELECT {_GAME_ROW_COLUMNS} FROM games
                WHERE CAST(status AS TEXT) IN ('active', 'waiting') AND (CAST(white_user AS TEXT) = ? OR CAST(black_user AS TEXT) = ?
                      OR (CAST(status AS TEXT) = 'waiting' AND CAST(creator_user AS TEXT) = ?))  -- Beta 129 (500#163)
                ORDER BY (CAST(created_at AS TEXT) IS NULL) DESC, CAST(created_at AS TEXT) ASC, CAST(id AS TEXT) ASC  -- Beta 120: BLOB não bagunça a ordem; Ciclo 10: NULL primeiro (SQLite)
                LIMIT 20
            """, (username, username, username)).fetchall()
            if not active_games:
                break
            for old_game in active_games:
                if _as_text(old_game['status']) == 'waiting' or _as_text(old_game['game_type']) == 'bot':  # Beta 102
                    # Beta 87 (A2): jogo lido como 'waiting' só aborta se AINDA
                    # estiver waiting — no PostgreSQL o oponente pode ter
                    # ativado a partida entre a leitura e aqui, e o UPDATE
                    # antigo (IN active/waiting) abortava a partida recém-
                    # ativada dos dois. Jogo de bot mantém a guarda ampla.
                    waiting_only = "AND CAST(status AS TEXT) = 'waiting'" if _as_text(old_game['status']) == 'waiting' and _as_text(old_game['game_type']) != 'bot' else "AND CAST(status AS TEXT) IN ('active', 'waiting')"  # Beta 102
                    conn.execute(f"""
                        UPDATE games SET status = 'aborted', winner = 'aborted',
                                         termination_reason = 'Partida encerrada automaticamente ao entrar no online.',
                                         updated_at = CURRENT_TIMESTAMP
                        WHERE CAST(id AS TEXT) = ? {waiting_only}
                    """, (old_game['id'],))
                else:
                    winner = 'black' if _as_text(old_game['white_user']) == username else 'white'
                    auto_status = 'resigned'
                    auto_reason = 'Desistência automática ao entrar em outra partida online.'
                    # Beta 52: mesma regra do /resign — desistir contra quem não
                    # tem como dar mate por nenhuma sequência legal é empate,
                    # não vitória. Sem isso, entrar na fila premiava quem
                    # abandonava uma posição morta para o adversário.
                    old_board = _safe_board(old_game['fen'], _normalize_history(old_game['history']))
                    # Beta 115: bandeira já caída (ou posição terminal)
                    # liquida pelo relógio/tabuleiro ANTES da desistência
                    # automática — entrar na fila transformava a vitória
                    # por tempo de quem entrou em derrota com rating.
                    _old_turn = _effective_turn(old_game)
                    _old_initial = _clamp_time_initial(old_game['time_initial'])
                    # Beta 121: last_move_time lixo/NULL/futuro repara
                    # (guardado pelo cru) antes de decidir a bandeira.
                    _old_last = old_game['last_move_time']
                    _old_repaired = _repair_future_last_move(conn, _as_text(old_game['id']), _old_last)
                    if _old_repaired is not None:
                        _old_last = _old_repaired
                    if old_board is not None and old_board.is_game_over():
                        _over, _st, _win, _why = check_fide_end_conditions(old_board)
                        if _over:
                            auto_status, winner, auto_reason = _st, _win, _why
                    elif (old_board is not None and _old_initial > 0
                          and _old_last and _old_turn in ('w', 'b')):
                        _old_clock = _capped_clock(  # Beta 118/121: teto; texto nao ressuscita cheio
                            old_game['white_time'] if _old_turn == 'w' else old_game['black_time'],
                            0)
                        _old_elapsed = max(0.0, time.time() - _epoch_seconds(
                            _old_last, time.time()))
                        if clock_expired(_old_clock - _old_elapsed):
                            winner, auto_reason = check_timeout_fide(
                                old_board, 'white' if _old_turn == 'w' else 'black')
                            auto_status = 'timeout'
                    if auto_status == 'resigned' and old_board is not None and not mate_possible(
                            old_board, chess.WHITE if winner == 'white' else chess.BLACK):
                        winner = 'draw'
                        auto_reason = 'Empate: o adversário não tem como dar xeque-mate por nenhuma sequência legal.'
                    # Beta 57: só liquida se o UPDATE guardado encerrou a partida
                    # (o /state do adversário pode ter liquidado um timeout entre
                    # a leitura das partidas ativas e aqui, no PostgreSQL).
                    # Beta 63: mesma guarda de last_move_time dos demais fins —
                    # se o adversário jogou um lance entre a leitura e este
                    # UPDATE (corrida possível no PostgreSQL, onde a trava
                    # global desta transação não bloqueia a trava por partida
                    # do /move), a posição lida ficou velha e a regra do mate
                    # impossível pode ter saído errada; sem casar o
                    # last_move_time, nada liquida aqui.
                    claimed_auto_resign = conn.execute("""
                        UPDATE games SET status = ?, winner = ?,
                                         termination_reason = ?,
                                         updated_at = CURRENT_TIMESTAMP
                        WHERE CAST(id AS TEXT) = ? AND CAST(status AS TEXT) = 'active' AND COALESCE(last_move_time, -1) = COALESCE(?, -1)
                    """, (auto_status, winner, auto_reason, old_game['id'], _old_last))  # Beta 121: guarda pelo reparado
                    if claimed_auto_resign.rowcount >= 1:
                        # Beta 131 (500#121/#122): desistência automática
                        # sem lance válido também não liquida rating
                        # (este caminho chama o settle direto, sem passar
                        # pela guarda central); moedas já exigem 10+.
                        _auto_no_moves = _resign_without_valid_moves(
                            conn, _as_text(old_game['id']))
                        if _auto_no_moves:
                            pass
                        elif _safe_int(old_game['rated'], 0):  # Beta 89: rated texto saneado
                            settle_pvp_ratings(conn, old_game['id'], _as_text(old_game['white_user']), _as_text(old_game['black_user']), winner, categorize_time_control(old_game['time_initial'], old_game['time_increment']))
                        elif _as_text(old_game['classic_mode']):  # Beta 100
                            settle_bermuda_pvp_rating(conn, old_game['id'], _as_text(old_game['classic_mode']),
                                                      _as_text(old_game['white_user']), _as_text(old_game['black_user']), winner, CLASSIC_MODES)
                        award_pvp_coins(conn, old_game['id'], _as_text(old_game['white_user']), _as_text(old_game['black_user']), winner,
                                        old_game['time_initial'], old_game['time_increment'], username)

        conn.execute("""
            INSERT INTO user_presence (username, last_seen_at) VALUES (?, CURRENT_TIMESTAMP)
            ON CONFLICT(username) DO UPDATE SET last_seen_at = CURRENT_TIMESTAMP
        """, (username,))
        cleanup_ephemeral_sessions(conn, username)
        minimum_rating = 0 if open_below else max(0, user_rating + min_offset)
        maximum_rating = (
            GAME_RANKED_MAX_RATING_CAP if open_above else max(0, user_rating + max_offset)
        )
        existing_queue = conn.execute(
            "SELECT status, time_control, game_id, rating, min_rating, max_rating FROM ranked_queue WHERE CAST(username AS TEXT) = ?",
            (username,)
        ).fetchone()
        # Beta 134 (500#162): re-join identico e o mesmo ritmo com a mesma
        # faixa RELATIVA ao rating gravado na vaga (offsets iguais, com os
        # mesmos clamps/aberturas do join). Se o rating da conta mudou
        # desde a entrada, min/max novos diferem dos gravados, mas o pedido
        # e o mesmo: refresca rating/faixa sem zerar queued_at. A igualdade
        # direta de min/max (Beta 93) continua valendo como identico.
        _old_queue_rating = (
            max(GAME_RATING_PLAUSIBLE_MIN, min(GAME_RATING_PLAUSIBLE_MAX, _safe_int(existing_queue['rating'], NEW_ACCOUNT_RATING) or NEW_ACCOUNT_RATING))
            if existing_queue else user_rating)
        _same_offsets = bool(existing_queue) and (
            (0 if open_below else max(0, _old_queue_rating + min_offset))
            == _safe_int(existing_queue['min_rating'], 0)
            and (GAME_RANKED_MAX_RATING_CAP if open_above else max(0, _old_queue_rating + max_offset))
            == _safe_int(existing_queue['max_rating'], 0))
        if (
            existing_queue
            and _as_text(existing_queue['status']) == 'waiting'  # Beta 102
            and canonical_time_control(_as_text(existing_queue['time_control'])) == time_control  # Beta 127 (500#177)
            # Beta 93: min/max em texto/BLOB nunca casavam na igualdade crua —
            # cada re-join apagava e recriava a vaga, zerando o tempo de espera.
            and (_same_offsets
                 or (_safe_int(existing_queue['min_rating'], 0) == minimum_rating
                     and _safe_int(existing_queue['max_rating'], 0) == maximum_rating))
        ):
            # Beta 134 (500#162): rating/faixa refrescam no re-join;
            # queued_at fica (tempo de espera preservado).
            # Beta 164 (300#11): o consentimento de outro ritmo tambem
            # refresca aqui — ligar/desligar nao zera a espera.
            conn.execute(
                "UPDATE ranked_queue SET rating = ?, min_rating = ?, max_rating = ?, "
                "allow_other_time_control = ?, heartbeat_at = CURRENT_TIMESTAMP "
                "WHERE CAST(username AS TEXT) = ? AND CAST(status AS TEXT) = 'waiting'",
                (user_rating, minimum_rating, maximum_rating,
                 1 if allow_other_time_control else 0, username))
            return jsonify({"success": True, "status": "queued", "rating": user_rating,
                            "allow_other_time_control": allow_other_time_control})
        conn.execute("DELETE FROM ranked_queue WHERE CAST(username AS TEXT) = ?", (username,))
        # Beta 127 (500#177): vagas antigas gravadas com zeros a esquerda
        # sao normalizadas aqui (fila e pequena e ja estamos em transacao
        # de escrita), para o poll e o pareamento casarem a string unica.
        _canonicalize_waiting_queue_time_controls(conn)

        # Beta 165 (300#40): candidato pela consulta unica; faixa
        # aberta ordena so pela espera, como antes.
        opponent = _find_ranked_queue_candidate(
            conn, username, time_control, minimum_rating,
            maximum_rating, user_rating,
            order_by_wait_only=(open_above or open_below))

        if not opponent:
            _insert_ranked_queue_waiting(
                conn, username, user_rating, minimum_rating,
                maximum_rating, time_control, allow_other_time_control)
            return jsonify({"success": True, "status": "queued", "rating": user_rating,
                            "allow_other_time_control": allow_other_time_control})

        # Beta 68: trava comum do par ANTES de reivindicar/criar (e depois
        # da busca do adversário, para não travar à toa): outro caminho
        # criando partida ativa para um dos dois espera aqui, e a
        # reconferência abaixo enxerga o estado já commitado. Sem casar,
        # este jogador volta para a fila como 'waiting'.
        opponent_name = _as_text(opponent['username'])  # Beta 116: nome em BLOB casa nas guardas
        lock_user_games_pair(conn, username, opponent_name)
        busy_now = conn.execute(
            "SELECT 1 FROM games WHERE CAST(status AS TEXT) = 'active' AND CAST(game_type AS TEXT) = 'pvp' AND (CAST(white_user AS TEXT) IN (?, ?) OR CAST(black_user AS TEXT) IN (?, ?)) LIMIT 1",
            (username, opponent_name, username, opponent_name)
        ).fetchone()
        if busy_now:
            _insert_ranked_queue_waiting(
                conn, username, user_rating, minimum_rating,
                maximum_rating, time_control, allow_other_time_control)
            return jsonify({"success": True, "status": "queued", "rating": user_rating,
                            "allow_other_time_control": allow_other_time_control})

        # Beta 56 (bug profundo): reivindicar a vaga do adversário ANTES de
        # criar a partida, com guarda de status. O poll de status pareia pelo
        # rematch_waiting_player sem a trava global do join; no PostgreSQL
        # (READ COMMITTED) ele podia reivindicar o mesmo adversário no meio
        # deste join e os dois criavam partidas para ele (reproduzido em
        # test_beta56 na sequência de SQL). Se a reivindicação falha, este
        # jogador volta para a fila esperando em vez de duplicar a partida.
        game_id = secrets.token_urlsafe(GAME_ID_TOKEN_BYTES)
        claimed = conn.execute(
            "UPDATE ranked_queue SET status = 'matched', game_id = ? WHERE CAST(username AS TEXT) = ? AND CAST(status AS TEXT) = 'waiting'",
            (game_id, opponent_name)
        )
        if claimed.rowcount < 1:
            _insert_ranked_queue_waiting(
                conn, username, user_rating, minimum_rating,
                maximum_rating, time_control, allow_other_time_control)
            return jsonify({"success": True, "status": "queued", "rating": user_rating,
                            "allow_other_time_control": allow_other_time_control})

        conn.execute("""
            UPDATE games SET status = 'aborted', winner = 'aborted',
                             termination_reason = 'Partida encerrada automaticamente ao entrar no online.',
                             updated_at = CURRENT_TIMESTAMP
            WHERE CAST(status AS TEXT) IN ('active', 'waiting') AND CAST(game_type AS TEXT) = 'bot'
              AND (CAST(white_user AS TEXT) = ? OR CAST(black_user AS TEXT) = ?)
        """, (opponent_name, opponent_name))
        time_initial, time_increment = parse_time_control(time_control)
        white_user, black_user = (username, opponent_name) if random.random() < GAME_COLOR_RANDOM_PROBABILITY else (opponent_name, username)
        creator_color = 'white' if white_user == username else 'black'
        # Beta 166 (300#41/#95): INSERT unico (core/db.insert_game).
        insert_game(conn, game_id=game_id, white_user=white_user,
                    black_user=black_user, creator_user=username,
                    creator_color=creator_color, game_type='pvp',
                    time_initial=time_initial, time_increment=time_increment,
                    white_time=float(time_initial),
                    black_time=float(time_initial),
                    last_move_time=time.time(), status='active', rated=1)
        # A vaga do adversário já foi reivindicada acima (Beta 56); aqui só
        # entra a linha 'matched' de quem chamou o join.
        conn.execute("""
            INSERT INTO ranked_queue (
                username, rating, min_rating, max_rating, time_control, status, game_id, queued_at,
                allow_other_time_control
            ) VALUES (?, ?, ?, ?, ?, 'matched', ?, CURRENT_TIMESTAMP, ?)
        """, (username, user_rating, minimum_rating, maximum_rating, time_control, game_id,
              1 if allow_other_time_control else 0))

    return jsonify({"success": True, "status": "matched", "game_id": game_id,
                    "allow_other_time_control": allow_other_time_control})

@game_bp.route('/matchmaking/ranked/status', methods=['GET'])
@rate_limit(max_requests=GAME_RANKED_QUEUE_STATUS_RATE_LIMIT, window_seconds=GAME_RATE_WINDOW_SECONDS)
def ranked_queue_status():
    """Consulta a fila ranqueada: esperando, pareado ou fora. Acesso: logado (so a propria vaga)."""
    username = session.get('username')
    if not username:
        return jsonify({"error": "Não autenticado."}), 401
    with get_db() as conn:
        # Beta 136 (500#195): poll de 2s nao escreve a cada vez —
        # presenca/heartbeat so atualizam se velhos (>5s; janelas de
        # frescor sao 90-120s, semantica igual, menos escrita).
        conn.execute("""
            INSERT INTO user_presence (username, last_seen_at) VALUES (?, CURRENT_TIMESTAMP)
            ON CONFLICT(username) DO UPDATE SET last_seen_at = CURRENT_TIMESTAMP
            WHERE CAST(user_presence.last_seen_at AS TEXT) < datetime('now', '-5 seconds')
               OR CAST(user_presence.last_seen_at AS TEXT) > datetime('now', '+5 seconds')
        """, (username,))
        conn.execute("UPDATE ranked_queue SET heartbeat_at = CURRENT_TIMESTAMP WHERE CAST(username AS TEXT) = ? AND CAST(status AS TEXT) = 'waiting' AND (heartbeat_at IS NULL OR CAST(heartbeat_at AS TEXT) < datetime('now', '-5 seconds') OR CAST(heartbeat_at AS TEXT) > datetime('now', '+5 seconds'))", (username,))
        cleanup_ephemeral_sessions(conn, username)
        # Beta 308 (latencia): a mesma consulta ja traz rating/faixa
        # da vaga e o rating da conta (subqueries), p/ o rematch do
        # poll nao reler a propria vaga nem users.rating — eram 2
        # SQL a mais a cada ~2 s de quem esta esperando. O payload
        # nao muda (colunas extras so vivem nesta requisicao).
        # Beta 326 (latencia): o COUNT de quem espera no mesmo ritmo
        # e o status do jogo pareado tambem vem como subqueries nesta
        # SELECT — eram +1 SQL por poll nos ramos waiting e matched.
        # Cada subquery repete o predicado CAST de antes; o gate
        # _cast_fiel so usa o valor fundido quando CAST(x AS TEXT) e
        # _as_text(x) sao iguais por construcao (texto, NULL ou BLOB
        # utf-8 valido) — BLOB invalido e numeros rodam o SELECT/COUNT
        # legado verbatim, payload identico nos dois caminhos.
        def _cast_fiel(valor):
            if valor is None or isinstance(valor, str):
                return True
            if isinstance(valor, (bytes, bytearray, memoryview)):
                try:
                    bytes(valor).decode('utf-8')
                    return True
                except UnicodeDecodeError:
                    return False
            return False
        queued = conn.execute(
            "SELECT status, game_id, time_control, allow_other_time_control, "
            "rating, min_rating, max_rating, "
"COALESCE((SELECT rating FROM online_profiles WHERE CAST(username AS TEXT) = CAST(ranked_queue.username AS TEXT) AND CAST(mode AS TEXT) = CASE CAST(ranked_queue.time_control AS TEXT) WHEN '60,0' THEN 'bullet' WHEN '60,1' THEN 'bullet' WHEN '120,0' THEN 'bullet' WHEN '120,1' THEN 'bullet' WHEN '600,0' THEN 'rapid' WHEN '600,3' THEN 'rapid' WHEN '600,5' THEN 'rapid' WHEN '900,10' THEN 'rapid' WHEN '1800,0' THEN 'rapid' ELSE 'blitz' END), (SELECT rating FROM users WHERE CAST(username AS TEXT) = CAST(ranked_queue.username AS TEXT))) AS user_rating, "
            "(SELECT 1 FROM users WHERE CAST(username AS TEXT) = CAST(ranked_queue.username AS TEXT)) AS user_exists, "
            "(SELECT COUNT(*) FROM ranked_queue rq2 WHERE CAST(rq2.status AS TEXT) = 'waiting' AND CAST(rq2.time_control AS TEXT) = CASE WHEN ranked_queue.time_control IS NULL THEN '' ELSE CAST(ranked_queue.time_control AS TEXT) END) AS waiting_same_tc, "
            "(SELECT status FROM games WHERE CAST(id AS TEXT) = CAST(ranked_queue.game_id AS TEXT)) AS game_status, "
            "CAST((julianday('now') - julianday(queued_at)) * 86400 AS INTEGER) AS queued_seconds "
            "FROM ranked_queue WHERE CAST(username AS TEXT) = ?",
            (username,)
        ).fetchone()
        if not queued:
            return jsonify({"status": "idle"})
        if _as_text(queued['status']) == 'matched' and queued['game_id']:  # Beta 102
            if _cast_fiel(queued['game_id']):
                _game_status = _as_text(queued['game_status'])
            else:
                game = conn.execute("SELECT status FROM games WHERE CAST(id AS TEXT) = ?", (_as_text(queued['game_id']),)).fetchone()
                _game_status = _as_text(game['status']) if game else ''
            if _game_status == 'active':  # Beta 102
                return jsonify({"status": "matched", "game_id": _as_text(queued['game_id'])})
            # Beta 129 (500#161): so a propria vaga — apagar as duas
            # roubava o game_id de quem ainda nao fez poll.
            conn.execute("DELETE FROM ranked_queue WHERE CAST(game_id AS TEXT) = ? AND CAST(username AS TEXT) = ?", (_as_text(queued['game_id']), username))
            return jsonify({"status": "idle"})
        if _as_text(queued['status']) == 'waiting':  # Beta 102
            # Beta 44: heartbeat já atualizado no início desta consulta; repetir aqui era uma escrita a mais por poll.
            # Beta 308: a vaga ja lida (e a presenca throttled acima)
            # sao reaproveitadas pelo rematch — sem releitura da
            # vaga, sem users.rating separado, sem 2o INSERT de
            # presenca incondicional no mesmo poll.
            matched_game = rematch_waiting_player(conn, username, queued_row=queued, presence_done=True)
            if matched_game:
                return jsonify({"status": "matched", "game_id": matched_game})
        if _cast_fiel(queued['time_control']):
            waiting = queued['waiting_same_tc']
        else:
            waiting = conn.execute(
                "SELECT COUNT(*) AS n FROM ranked_queue WHERE CAST(status AS TEXT) = 'waiting' AND CAST(time_control AS TEXT) = ?",
                (_as_text(queued['time_control']),)).fetchone()['n']
        return jsonify({"status": _as_text(queued['status']),
                        "queued_seconds": max(0, queued['queued_seconds'] or 0),
                        # Beta 164 (300#11): consentimento vigente da
                        # propria vaga (so 1 inteiro conta; lixo = nao).
                        "allow_other_time_control": queued['allow_other_time_control'] == 1,
                        "waiting_players": waiting})

def _refresh_ranked_queue_rating(conn, username, me, prefetched_rating=None,
                                 prefetched_user_exists=None):
    """Beta 134 (500#162): rating/faixa da vaga acompanham a conta.

    O rating pode mudar com a vaga aberta (outra liquidacao, ajuste); sem
    refrescar, o pareamento usava rating/faixa velhos ate sair da fila.
    Rele users.rating saneado/clampado como no join, desloca min/max pelo
    delta preservando limite aberto (min 0 nao desloca; max 2147483647 nao
    desloca), clamp min/max >= 0 e max <= 2147483647. So vaga 'waiting';
    queued_at e vaga 'matched' nao sao tocados. Sem mudanca de rating,
    nenhuma escrita. Devolve (rating, min_rating, max_rating) vigentes,
    ou None se a conta sumiu / a vaga deixou de esperar no meio.
    Beta 308: prefetched_user_exists nao-None dispensa a releitura de
    users (o poll ja trouxe user_rating/user_exists na consulta da
    vaga, na mesma transacao/leitura); None = comportamento antigo.
    """
    old_rating = max(GAME_RATING_PLAUSIBLE_MIN, min(GAME_RATING_PLAUSIBLE_MAX, _safe_int(me['rating'], NEW_ACCOUNT_RATING) or NEW_ACCOUNT_RATING))
    old_min = _safe_int(me['min_rating'], 0)
    old_max = _safe_int(me['max_rating'], GAME_RANKED_MAX_RATING_CAP)
    if prefetched_user_exists is not None:
        if not prefetched_user_exists:
            return None
        raw_fresh_rating = prefetched_rating
    else:
        user = conn.execute(
            "SELECT rating FROM users WHERE CAST(username AS TEXT) = ?",
            (username,)).fetchone()
        if not user:
            return None
        raw_fresh_rating = user['rating']
        # Ciclo 2: refresh le o rating da classe do ritmo da vaga.
        _parsed_tc = parse_time_control(_as_text(me['time_control']))
        if _parsed_tc:
            raw_fresh_rating, _calib = online_profile_rating(
                conn, username, online_class_mode(*_parsed_tc),
                _safe_int(raw_fresh_rating, NEW_ACCOUNT_RATING) or NEW_ACCOUNT_RATING)
    fresh_rating = max(GAME_RATING_PLAUSIBLE_MIN, min(GAME_RATING_PLAUSIBLE_MAX, _safe_int(raw_fresh_rating, NEW_ACCOUNT_RATING) or NEW_ACCOUNT_RATING))
    delta = fresh_rating - old_rating
    if not delta:
        # Sem escrita; so clampa limite corrompido no retorno p/ parear.
        return old_rating, max(0, old_min), max(0, min(GAME_RANKED_MAX_RATING_CAP, old_max))
    new_min = max(0, old_min + delta) if old_min > 0 else 0
    new_max = GAME_RANKED_MAX_RATING_CAP if old_max >= GAME_RANKED_MAX_RATING_CAP else max(0, min(GAME_RANKED_MAX_RATING_CAP, old_max + delta))
    updated = conn.execute(
        "UPDATE ranked_queue SET rating = ?, min_rating = ?, max_rating = ? "
        "WHERE CAST(username AS TEXT) = ? AND CAST(status AS TEXT) = 'waiting'",
        (fresh_rating, new_min, new_max, username))
    if updated.rowcount < 1:
        return None
    return fresh_rating, new_min, new_max


def rematch_waiting_player(conn, username, queued_row=None, presence_done=False):
    """Re-busca a cada poll de status, p/ dois esperando se acharem.

    Beta 164 (300#11): o ritmo escolhido e o contrato — so pareia
    com ritmo DIFERENTE se os dois consentiram no join
    (allow_other_time_control) e os dois ja esperam ha pelo menos
    CROSS_TIME_CONTROL_MIN_WAIT_SECONDS; nesse caso vale o ritmo
    de quem espera ha mais tempo (empate: o do adversario, como
    antes). Sem consentimento dos dois, so o ritmo exato, sem
    prazo: ninguem cai num bullet/rapid que nao pediu.
    Beta 308: queued_row (vaga ja lida pelo poll, com user_rating/
    user_exists) dispensa a releitura da vaga e de users.rating;
    presence_done=True dispensa o INSERT de presenca incondicional
    (o poll ja gravou a presenca throttled na mesma requisicao).
    Sem os dois, o comportamento e o antigo.
    """
    if queued_row is not None:
        me = queued_row
        # Beta 164: normaliza ritmo legado antes de comparar (o join
        # ja fazia; sem isto, '060,00' x '60,0' so pareava pela
        # expansao removida). Fila pequena, escrita so se houver
        # forma legada. Beta 308: a propria vaga legada canoniza na
        # hora (checagem local, sem SQL); a varredura dos outros
        # roda no maximo 1x/60 s por processo neste caminho de poll
        # (o join canoniza sem throttle a cada entrada).
        _meu_ritmo = _as_text(me['time_control'])
        _canonico = canonical_time_control(_meu_ritmo)
        _canonicalize_waiting_queue_time_controls(
            conn, throttle_seconds=0 if (_canonico and _canonico != _meu_ritmo) else 60)
    else:
        # Beta 164: normaliza ritmo legado antes de comparar (o join ja
        # fazia; sem isto, '060,00' x '60,0' so pareava pela expansao
        # removida). Fila pequena, escrita so se houver forma legada.
        _canonicalize_waiting_queue_time_controls(conn)
        me = conn.execute(
            "SELECT rating, min_rating, max_rating, time_control, status, "
            "allow_other_time_control, "
            "CAST((julianday('now') - julianday(queued_at)) * 86400 AS INTEGER) AS queued_seconds "
            "FROM ranked_queue WHERE CAST(username AS TEXT) = ?",
            (username,)
        ).fetchone()
    if not me or _as_text(me['status']) != 'waiting':  # BLOB não trava o pareamento
        return None
    # Beta 134 (500#162): refresca rating/faixa ANTES de parear (e mesmo
    # se o pareamento for recusado abaixo, a vaga fica atualizada).
    # Beta 308: com a vaga pre-lida, o rating da conta vem junto.
    if queued_row is not None:
        _refreshed = _refresh_ranked_queue_rating(
            conn, username, me,
            prefetched_rating=me['user_rating'],
            prefetched_user_exists=me['user_exists'])
    else:
        _refreshed = _refresh_ranked_queue_rating(conn, username, me)
    if _refreshed is None:
        return None
    _fresh_rating, _fresh_min, _fresh_max = _refreshed
    # Beta 62 (bug profundo): a busca do adversário já exclui quem está em
    # partida PvP ativa, mas não conferia o próprio jogador. Quem enfileira
    # e entra numa partida ativa por outro caminho (link, direto, clube)
    # continuava com a vaga 'waiting'; o próximo poll pareava os dois e
    # criava uma segunda partida ativa para quem já estava jogando. Sem
    # parear enquanto o próprio jogador estiver em partida PvP ativa (a
    # vaga continua na fila e volta a valer quando a partida acabar).
    self_active = conn.execute(
        "SELECT 1 FROM games WHERE CAST(status AS TEXT) = 'active' AND CAST(game_type AS TEXT) = 'pvp' AND (CAST(white_user AS TEXT) = ? OR CAST(black_user AS TEXT) = ?) LIMIT 1",
        (username, username)
    ).fetchone()
    if self_active:
        return None
    # Beta 308: o poll de status ja gravou a presenca (throttled a
    # >5 s, no topo da mesma requisicao); repetir incondicional era
    # 1 escrita a mais por poll. Sem presence_done, mantem o antigo.
    if not presence_done:
        conn.execute("""
            INSERT INTO user_presence (username, last_seen_at) VALUES (?, CURRENT_TIMESTAMP)
            ON CONFLICT(username) DO UPDATE SET last_seen_at = CURRENT_TIMESTAMP
        """, (username,))
    # Beta 164 (300#11): outro ritmo so com consentimento dos DOIS
    # e espera minima dos DOIS. Consentimento corrompido (texto/
    # BLOB/NULL) nao conta: so o inteiro 1 gravado pelo join.
    # queued_at corrompido/futuro da espera NULL/negativa = sem cruzado.
    my_time_control = canonical_time_control(_as_text(me['time_control'])) \
        or _as_text(me['time_control'])
    if my_time_control not in TIME_CONTROLS:
        # Beta 289 (500#120): vaga legada personalizada nao pareia (nem
        # pelo cruzado, onde o ritmo da partida poderia ser o dela).
        return None
    my_queued_seconds = me['queued_seconds'] or 0
    cross_ok_mine = me['allow_other_time_control'] == 1 \
        and my_queued_seconds >= CROSS_TIME_CONTROL_MIN_WAIT_SECONDS
    # Beta 120: rating da própria vaga fora da faixa (corrompido na fila)
    # distorcia BETWEEN/ORDER BY do pareamento; clamp 100..10000 (400 padrão).
    # Beta 134 (500#162): ja vem refrescado da conta (clamp igual ao join).
    my_rating = _fresh_rating
    # Beta 165 (300#40): candidato pela consulta unica (guardas e
    # CAST das Betas 91/121/164 moram no helper). Cruzado so com o
    # consentimento+espera de quem polla; o do candidato o helper
    # confere no SQL.
    opponent = _find_ranked_queue_candidate(
        conn, username, my_time_control, _fresh_min, _fresh_max,
        my_rating, allow_cross_time_control=cross_ok_mine,
        my_queued_seconds=my_queued_seconds)
    if not opponent:
        return None
    # Beta 68 (bug profundo): este poll era o único caminho de criação
    # PvP SEM trava nenhuma. A conferência da Beta 62 (ninguém em partida
    # ativa) lia o estado commitado e o INSERT vinha depois: um aceite
    # direto/clube/revanche/join commitando no meio colocava o mesmo
    # jogador em duas partidas ativas (sequência reproduzida em
    # test_beta68). Agora o poll toma a trava comum do par antes de
    # reconferir e reivindicar — todos os caminhos de ativação tomam a
    # mesma trava, então quem chega depois espera e relê.
    opponent_name = _as_text(opponent['username'])  # Beta 116: nome em BLOB casa nas guardas
    lock_user_games_pair(conn, username, opponent_name)
    busy_now = conn.execute(
        "SELECT 1 FROM games WHERE CAST(status AS TEXT) = 'active' AND CAST(game_type AS TEXT) = 'pvp' AND (CAST(white_user AS TEXT) IN (?, ?) OR CAST(black_user AS TEXT) IN (?, ?)) LIMIT 1",
        (username, opponent_name, username, opponent_name)
    ).fetchone()
    if busy_now:
        return None
    # Beta 164 (300#11): ritmo da partida — exato e o ritmo comum;
    # cruzado consentido vale o de quem espera ha mais tempo
    # (empate: adversario, como antes da Beta 164). Ritmo gravado
    # corrompido nao derruba p/ o padrao se o outro lado e valido
    # (antes, 'lixo' do adversario vencia o ritmo bom de quem polla).
    opponent_time_control = canonical_time_control(
        _as_text(opponent['time_control'])) or _as_text(opponent['time_control'])
    cross_time_control = opponent_time_control != my_time_control
    if cross_time_control and my_queued_seconds > (opponent['queued_seconds'] or 0):
        chosen_time_control = my_time_control
        fallback_time_control = opponent_time_control
    else:
        chosen_time_control = opponent_time_control
        fallback_time_control = my_time_control
    parsed_tc = parse_time_control(chosen_time_control) \
        or parse_time_control(fallback_time_control) \
        or TIME_CONTROLS[DEFAULT_TIME_CONTROL]
    time_initial, time_increment = parsed_tc
    game_id = secrets.token_urlsafe(GAME_ID_TOKEN_BYTES)
    # The atomic UPDATE claims both rows; if another request already matched one, nothing changes.
    # Beta 68: a guarda NOT EXISTS na MESMA declaração fecha a janela
    # entre a reconferência e a reivindicação (cinto e suspensório).
    # Beta 164: a guarda de ritmo/consentimento vai na MESMA
    # declaracao, valendo p/ as duas vagas — revogar o consentimento
    # ou trocar de ritmo entre a busca e a reivindicacao desfaz o
    # pareamento (claim parcial e revertido abaixo), nunca cria
    # partida num ritmo que um dos dois ja nao aceita.
    if cross_time_control:
        claim_guard = ("AND allow_other_time_control = 1 "
                       "AND CAST(time_control AS TEXT) IN (?, ?)")
        claim_guard_params = (my_time_control, opponent_time_control)
    else:
        claim_guard = "AND CAST(time_control AS TEXT) = ?"
        claim_guard_params = (my_time_control,)
    claimed = conn.execute(
        f"""UPDATE ranked_queue SET status = 'matched', game_id = ?
           WHERE CAST(username AS TEXT) IN (?, ?) AND CAST(status AS TEXT) = 'waiting'
             {claim_guard}
             AND NOT EXISTS (
                 SELECT 1 FROM games g WHERE CAST(g.status AS TEXT) = 'active' AND CAST(g.game_type AS TEXT) = 'pvp'
                   AND (CAST(g.white_user AS TEXT) IN (?, ?) OR CAST(g.black_user AS TEXT) IN (?, ?))
             )""",
        (game_id, username, opponent_name) + claim_guard_params
        + (username, opponent_name, username, opponent_name)
    )
    # Beta 121: gemeas TEXT+BLOB na fila dao rowcount>2; o que prova o
    # pareamento e os DOIS jogadores matched neste game_id.
    _matched = { _as_text(_r['username']) for _r in conn.execute(
        "SELECT username FROM ranked_queue WHERE CAST(game_id AS TEXT) = ? "
        "AND CAST(status AS TEXT) = 'matched'", (game_id,)).fetchall() }
    if claimed.rowcount < GAME_RANKED_MATCHED_PLAYER_COUNT or not {username, opponent_name} <= _matched:
        # Beta 116: desfaz SÓ a reivindicação parcial (as vagas que
        # este UPDATE marcou com o game_id recém-gerado). O rollback
        # antigo desfazia também presença/heartbeat/limpeza do poll
        # inteiro, e o jogador sumia da fila por um pareamento que
        # nem aconteceu.
        conn.execute(
            "UPDATE ranked_queue SET status = 'waiting', game_id = NULL "
            "WHERE CAST(game_id AS TEXT) = ? AND CAST(status AS TEXT) = 'matched'",
            (game_id,))
        return None
    conn.execute("""
        UPDATE games SET status = 'aborted', winner = 'aborted',
                         termination_reason = 'Partida encerrada automaticamente ao entrar no online.',
                         updated_at = CURRENT_TIMESTAMP
        WHERE CAST(status AS TEXT) IN ('active', 'waiting') AND CAST(game_type AS TEXT) = 'bot'
          AND (CAST(white_user AS TEXT) IN (?, ?) OR CAST(black_user AS TEXT) IN (?, ?))
    """, (username, opponent_name, username, opponent_name))
    white_user, black_user = (username, opponent_name) if random.random() < GAME_COLOR_RANDOM_PROBABILITY else (opponent_name, username)
    # Beta 166 (300#41/#95): INSERT unico (core/db.insert_game).
    insert_game(conn, game_id=game_id, white_user=white_user,
                black_user=black_user, creator_user=username,
                creator_color='white' if white_user == username else 'black',
                game_type='pvp', time_initial=time_initial,
                time_increment=time_increment,
                white_time=float(time_initial),
                black_time=float(time_initial),
                last_move_time=time.time(), status='active', rated=1)
    return game_id


@game_bp.route('/matchmaking/ranked/leave', methods=['POST'])
@rate_limit(max_requests=GAME_RANKED_QUEUE_LEAVE_RATE_LIMIT, window_seconds=GAME_RATE_WINDOW_SECONDS)
def ranked_queue_leave():
    """Sai da fila ranqueada. Acesso: logado (so a propria vaga).

    Ciclo 6: cancelar no instante do pareamento respondia sucesso
    fingindo cancelamento — a partida existia e o adversario
    esperava o abort. Contrato: vaga waiting apagada -> 200
    {success, status:'cancelled'}; sem vaga -> 200 status 'idle';
    ja pareado com partida ativa -> 409 {success:false,
    code:'already_matched', status:'matched', game_id, opponent,
    game_status} p/ o front abrir a partida (ou oferecer
    desistir explicito); pareado com partida encerrada/ausente ->
    200 status 'finished' (nada a cancelar). Cliente antigo que
    ignora a resposta fica igual; o que confere r.ok ve erro em
    vez de "cancelado" falso — nunca pior.
    """
    username = session.get('username')
    if not username:
        return jsonify({"error": "Não autenticado."}), 401
    with get_db() as conn:
        # DELETE guardado primeiro (atomico contra o claim do
        # pareamento, que tambem exige status='waiting'): se
        # apagou, nao pareia depois; se nao apagou, le o estado
        # real da vaga/partida e responde a verdade.
        deleted = conn.execute(
            "DELETE FROM ranked_queue WHERE CAST(username AS TEXT) = ? "
            "AND CAST(status AS TEXT) = 'waiting'", (username,))
        if deleted.rowcount:
            return jsonify({"success": True, "status": "cancelled"})
        row = conn.execute(
            "SELECT CAST(q.status AS TEXT) AS queue_status, "
            "CAST(q.game_id AS TEXT) AS game_id, "
            "CAST(g.status AS TEXT) AS game_status, "
            "CAST(g.white_user AS TEXT) AS white_user, "
            "CAST(g.black_user AS TEXT) AS black_user "
            "FROM ranked_queue q LEFT JOIN games g "
            "ON CAST(g.id AS TEXT) = CAST(q.game_id AS TEXT) "
            "WHERE CAST(q.username AS TEXT) = ?",
            (username,)).fetchone()
    if row and _as_text(row['queue_status']) == 'matched' \
            and _as_text(row['game_id']):
        if _as_text(row['game_status']) == 'active':
            opponent = (_as_text(row['black_user'])
                        if _as_text(row['white_user']) == username
                        else _as_text(row['white_user']))
            return jsonify({
                "success": False,
                "error": "Você já pareou: a partida já começou.",
                "code": "already_matched",
                "status": "matched",
                "game_id": _as_text(row['game_id']),
                "game_status": "active",
                "opponent": opponent}), 409
        return jsonify({"success": True, "status": "finished",
                        "game_id": _as_text(row['game_id'])})
    return jsonify({"success": True, "status": "idle"})

FIRST_MOVE_LIMIT_SECONDS = 20
# Beta 190 (MELHORIAS_300 #100, parcial): limiares do ritmo longo
# no limite do primeiro lance, com os MESMOS valores de antes
# (900+ s de ritmo inicial -> 60 s; 1800+ s -> 120 s).
GAME_FIRST_MOVE_LONG_INITIAL_SECONDS = 900  # ritmo inicial longo
GAME_FIRST_MOVE_LONGER_INITIAL_SECONDS = 1800  # ritmo inicial muito longo
GAME_FIRST_MOVE_LONG_LIMIT_SECONDS = 60.0  # folga do primeiro lance (longo)
GAME_FIRST_MOVE_LONGER_LIMIT_SECONDS = 120.0  # folga do primeiro lance (muito longo)

# Tolerância de rede: só dá bandeira quando o tempo estourou por MAIS que isto. O relógio do servidor
# começa quando ele termina de calcular, mas o jogador só vê a posição depois da viagem da resposta;
# sem folga, quem jogava com ~1 s no relógio perdia por latência mesmo tendo lançado o lance a tempo.
# O tempo é descontado normalmente (nunca fica negativo) e o incremento é somado depois.
MOVE_LAG_GRACE_SECONDS = 0.5
# Beta 346 (relato do Gabriel: "o tempo do bot chega a 0 e mesmo
# assim a partida continua"): POLITICA DO RELOGIO DO BOT.
# - Bot NAO tem graca de lag de rede (ele nao tem rede): bandeira
#   em restante <= 0 depois de pensar de verdade (bot_clock_expired).
#   A graca de 0,5 s segue so para humano (clock_expired), PvP e
#   lag humano intocados.
# - Beta 295 segue: ausencia do jogador nao conta contra o bot; o
#   bot paga o pensamento real (parede do calculo, fila e fallback
#   incluidos), em /move, resgate, restore e criacao. Incremento
#   so entra se nao estourou; mate pensando alem do relogio e
#   timeout, nao mate.
# - Mostrador nunca mostra 0:00 com partida ativa na vez do bot:
#   enquanto o servidor nao liquidou, o relogio exibido do bot tem
#   piso de 0,05 s (a ausencia nao e pensamento dele).
BOT_CLOCK_DISPLAY_FLOOR_SECONDS = 0.05
# O relógio do servidor também conta a ida e a volta da internet. O app mede quanto tempo a pessoa levou de verdade
# (client_elapsed_ms) e o servidor devolve a diferença, no máximo 1 s por lance, para não beneficiar quem manipular o aparelho (teto de 250 ms na beta).
LAG_COMPENSATION_MAX_SECONDS = 0.25
# Beta 201 (MELHORIAS_300 #100, parcial): escala do orcamento de
# lag e janela de plausibilidade numa fonte so, com os MESMOS
# valores de antes. O orcamento total por jogador e 1 s por
# minuto de relogio inicial, com piso de 1 s e teto de 10 s; o
# divisor de minutos nomeado na Beta 214 (mesmo valor).
# Os divisores de ms abaixo seguem nomeados desde a Beta 206. A janela de
# plausibilidade de 2 s descarta a medicao do cliente quando a
# diferenca servidor-cliente passa dela (forja provavel).
GAME_LAG_BUDGET_MIN_SECONDS = 1.0  # piso do orcamento total de lag
GAME_LAG_BUDGET_MAX_SECONDS = 10.0  # teto do orcamento total de lag
GAME_LAG_PLAUSIBILITY_WINDOW_SECONDS = 2.0  # diferenca maxima aceita servidor-cliente
# Ciclo 2 (anti-forja): a folga de premove/animacao NAO renasce a cada
# lance. lag_credit_* guarda o credito NAO verificado ja usado, com teto
# orcamento+folga unica; a entrega medida pelo servidor (1a entrega do
# /state da posicao + animacao) nao consome o pool.
# Ciclo 3 (P5): poll atrasado de proposito + animacao declarada no teto
# rendiam 0,675 s gratis por lance para sempre no bullet. O gratis por
# lance agora tem teto: metade da cadencia do poll (espera media honesta
# ate a 1a entrega) + animacao maxima = 0,475 s bullet / 0,675 s demais.
# O excedente continua creditado, mas sai do pool (o chamador cobra
# credito - verificado); pool esgotado, o excedente desconta do relogio.
GAME_LAG_ALLOWANCE_SECONDS = 0.90   # folga unica alem do orcamento
GAME_LAG_NET_ALLOWANCE_SECONDS = 0.35  # rede alem da entrega, do pool
GAME_ANIM_CREDIT_MAX_SECONDS = 0.275   # animacao real (declarar 350 nao rende mais)
GAME_LAG_POLL_CAP_BULLET_SECONDS = 0.40  # cadencia do poll ate 2 min
GAME_LAG_POLL_CAP_SECONDS = 0.80         # cadencia do poll nos demais ritmos
_state_served = {}
_state_served_lock = threading.Lock()


def _record_state_served(game_id, username, history_len):
    """Registra a 1a entrega da posicao ao jogador (poll repetido nao
    renova). Memoria do processo (worker unico); teto e expiracao simples."""
    if not game_id or not username:
        return
    now = time.time()
    with _state_served_lock:
        key = (str(game_id), str(username))
        current = _state_served.get(key)
        # So a mesma posicao nao renova. Historico menor (takeback/
        # restauracao) e posicao nova: registra de novo, senao o
        # registro velho (peek nao consome) bloquearia a entrega.
        if current is not None and current[0] == history_len:
            return
        if len(_state_served) > 5000:
            for old_key in [k for k, v in _state_served.items()
                            if now - v[1] > 600]:
                del _state_served[old_key]
        _state_served[key] = (history_len, now)


def _verified_delivery(game_id, username, history_len, last_move_epoch,
                       time_initial, anim_delay_ms):
    """Credito GRATIS da entrega verificada ou None sem registro valido.

    Ciclo 3 (P5/P6): e um peek, nao consome o registro -- quem consome e
    _consume_verified_delivery, so depois do lance aceito como legal,
    para lance ilegal nao queimar a entrega do retry. O valor tem teto
    gratis por lance (metade da cadencia do poll + animacao maxima):
    poll atrasado de proposito e animacao declarada alem disso nao
    rendem gratis ilimitado; o excedente o chamador cobra do pool."""
    with _state_served_lock:
        entry = _state_served.get((str(game_id), str(username)))
    if entry is None or entry[0] != history_len:
        return None
    served_at = entry[1]
    if not last_move_epoch or served_at < last_move_epoch:
        return None
    poll_cap = (GAME_LAG_POLL_CAP_BULLET_SECONDS
                if (time_initial or 0) <= 120 else GAME_LAG_POLL_CAP_SECONDS)
    anim_s = 0.0
    parsed_anim = parse_bounded_integer(anim_delay_ms, 0, 350)
    if parsed_anim is not None:
        anim_s = min(GAME_ANIM_CREDIT_MAX_SECONDS,
                     parsed_anim / GAME_MS_PER_SECOND)
    free_cap = round(poll_cap / 2 + GAME_ANIM_CREDIT_MAX_SECONDS, 6)
    return min(min(served_at - last_move_epoch, poll_cap) + anim_s, free_cap)


def _consume_verified_delivery(game_id, username, history_len):
    """Consome o registro de entrega (lance legal aceito). Devolve a
    entrada consumida p/ restaurar se a gravacao do lance nao casar."""
    with _state_served_lock:
        key = (str(game_id), str(username))
        entry = _state_served.get(key)
        if entry is None or entry[0] != history_len:
            return None
        del _state_served[key]
        return entry


def _restore_verified_delivery(game_id, username, entry):
    """Devolve o registro consumido quando o lance nao foi gravado
    (UPDATE nao casou): o retry legitimo nao drena o pool. A guarda de
    history_len impede reusar a entrega numa posicao seguinte."""
    if entry is None:
        return
    with _state_served_lock:
        key = (str(game_id), str(username))
        current = _state_served.get(key)
        if current is None or current[0] < entry[0]:
            _state_served[key] = entry
# Beta 202 (MELHORIAS_300 #100, parcial): sorteio de cor e
# divisor da renovacao da lease do bot numa fonte so, com os
# MESMOS valores de antes. A probabilidade 0,5 e o lance de
# moeda puro dos caminhos de criacao/revanche (sem viés); o
# divisor 4,0 faz a renovacao a cada quarto do TTL da lease.
GAME_COLOR_RANDOM_PROBABILITY = 0.5  # sorteio de cor 50/50 na criacao/revanche
GAME_BOT_THINKING_LEASE_RENEW_DIVISOR = 4.0  # renovacao a cada quarto do TTL
# Beta 203 (MELHORIAS_300 #100, parcial): par completo da fila
# ranqueada numa fonte só. O 2 da fila é o par completo: só há
# pareamento quando os dois jogadores estão marcados com o mesmo
# game_id. (Beta 289, 500#110: a graça de 1 s sobre o pensamento
# previsto saiu — o desconto do relógio do bot é o tempo real, ver
# _bot_clock_elapsed.)
GAME_RANKED_MATCHED_PLAYER_COUNT = 2  # par completo no pareamento da fila


def lag_compensation_budget(time_initial) -> float:
    """Beta 147 (500#105): orcamento TOTAL de credito de lag por
    jogador nesta partida, em segundos. Sem ele, forjar
    servidor-0,25 s a cada lance rendia tempo sem teto (40 lances =
    10 s gratis num bullet). Escala com o ritmo (1 s por minuto de
    relogio inicial, teto 10 s): rede honesta de ~100 ms por lance
    cabe folgada, forja fica limitada ao orcamento. Sem relogio ou
    ritmo corrompido, orcamento zero (nada a compensar)."""
    initial = _safe_float(time_initial, 0)
    if initial != initial or initial in (float('inf'), float('-inf')) \
            or initial <= 0:
        return 0.0
    return min(GAME_LAG_BUDGET_MAX_SECONDS, max(GAME_LAG_BUDGET_MIN_SECONDS, initial / GAME_LAG_SECONDS_PER_MINUTE))


def apply_lag_compensation(server_elapsed: float, client_elapsed_ms,
                           budget_remaining=None, is_premove: bool = False,
                           anim_delay_ms=0, verified_delivery=None) -> float:
    client_elapsed = parse_bounded_integer(client_elapsed_ms, 0, GAME_MOVE_CLIENT_ELAPSED_MAX_MS)
    if client_elapsed is None:
        return server_elapsed
    client_s = client_elapsed / GAME_MS_PER_SECOND
    # Beta 127 (500#105, parcial): janela de plausibilidade. Cliente
    # honesto mede quase o mesmo tempo que o servidor (diferenca = rede +
    # animacao/poll, abaixo de 2 s); declarar 0/1 ms num lance que levou 10 s
    # no servidor e descartado como forja.
    if server_elapsed - client_s > GAME_LAG_PLAUSIBILITY_WINDOW_SECONDS:
        return server_elapsed
    # Beta 332: animacao da peca do adversario (~275 ms) e premove instantaneo
    # (client_elapsed <= 50 ms) nao podem descontar do relogio do jogador.
    anim_s = 0.0
    if anim_delay_ms:
        parsed_anim = parse_bounded_integer(anim_delay_ms, 0, 350)
        if parsed_anim is not None:
            anim_s = min(GAME_ANIM_CREDIT_MAX_SECONDS, parsed_anim / GAME_MS_PER_SECOND)
    raw_gap = max(0.0, server_elapsed - client_s)
    if budget_remaining is None:
        # Compatibilidade (testes/chamadores sem orcamento): tetos de antes.
        if is_premove and client_elapsed <= 50:
            credit = min(raw_gap, 1.20)
        else:
            credit = min(raw_gap, LAG_COMPENSATION_MAX_SECONDS + anim_s)
        return max(client_s, server_elapsed - credit)
    # Ciclo 2: budget_remaining = pool nao verificado restante
    # (orcamento + folga unica - ja usado). A folga nao renasce.
    remaining = _safe_float(budget_remaining, 0)
    if remaining != remaining or remaining in (float('inf'), float('-inf')):
        remaining = 0.0
    remaining = max(0.0, remaining)
    verified = None
    if verified_delivery is not None:
        verified = _safe_float(verified_delivery, 0)
        if verified != verified or verified in (float('inf'), float('-inf')):
            verified = 0.0
        verified = max(0.0, verified)
    if is_premove and client_elapsed <= 50:
        if verified is not None:
            credit = min(raw_gap, 1.20,
                         verified + min(GAME_LAG_NET_ALLOWANCE_SECONDS, remaining))
        else:
            # Sem registro de entrega: folga de hoje, mas do pool (uma vez).
            credit = min(raw_gap, GAME_LAG_ALLOWANCE_SECONDS, remaining)
        return max(client_s, server_elapsed - credit)
    if verified is not None:
        credit = min(raw_gap,
                     verified + min(GAME_LAG_NET_ALLOWANCE_SECONDS, remaining))
    else:
        credit = min(raw_gap, LAG_COMPENSATION_MAX_SECONDS + anim_s, remaining)
    return max(client_s, server_elapsed - credit)

def clock_expired(remaining: float) -> bool:
    return remaining <= -MOVE_LAG_GRACE_SECONDS


def bot_clock_expired(remaining: float) -> bool:
    """Beta 346: bandeira do bot sem graca de lag (<= 0)."""
    return remaining <= 0


def _recorded_bot_flag(game_type, white_user, black_user,
                       white_time, black_time, time_initial):
    """Beta 346 (juiz): bandeira GRAVADA do bot (<= 0) liquida
    independente da vez -- ela caiu antes de qualquer lance/mate
    posterior do jogador. Devolve a cor do bot ou None."""
    if game_type != 'bot' or not time_initial or time_initial <= 0:
        return None
    if str(white_user).startswith('Bot:') and bot_clock_expired(white_time):
        return 'white'
    if str(black_user).startswith('Bot:') and bot_clock_expired(black_time):
        return 'black'
    return None

def _bot_display_clock(value, is_bot_side):
    """Correcao final 346 (juiz): piso do mostrador do bot no
    payload independente da vez. Gravado > 0 mas < 50 ms arredondava
    p/ 0.0 (1 casa) e a tela pintava 00:00 com partida ativa na vez
    do jogador. Lado do bot vivo sai com pelo menos o piso (0,05 ->
    0,1 no arredondamento); 0 exato (bandeira caida) segue 0 e o
    lado humano nao muda."""
    value = max(0.0, float(value))
    if is_bot_side and value > 0:
        value = max(BOT_CLOCK_DISPLAY_FLOOR_SECONDS, value)
    return round(value, GAME_CLOCK_DISPLAY_DECIMALS)


def _epoch_seconds(value, default=0.0):
    # last_move_time em BLOB: _safe_float cru devolve o padrão e o relógio
    # congelava (timeout/auto-abort nunca liquidavam no /state). Decodifica
    # só para o cálculo; a guarda de escrita segue com o valor cru lido,
    # que casa com a coluna sem perder precisão num CAST AS TEXT.
    if isinstance(value, (bytes, bytearray, memoryview)):
        value = _as_text(value)
    return _safe_float(value, default)


def _settle_flag_timeout(conn, *, board, flagged_color, game_id,
                         guard_last_move_time, game_type, white_user,
                         black_user, time_initial, time_increment, history,
                         bot_rating, classic_bot_rating, classic_mode,
                         classic_bot_number, bot_seal, actor, bot_coin_user,
                         bot_coin_is_white, seal_user, seal_winner_colors,
                         clear_offers, touch_updated_at):
    """Beta 162 (MELHORIAS_300 #39): liquidação de bandeira caída num
    lugar só — antes o bloco brancas/pretas era copiado nas rotas
    /state, /move e /claim_timeout (6 cópias), e correção numa rota
    não chegava nas outras.

    As diferenças reais entre as rotas seguem preservadas por
    parâmetro, sem mudar comportamento:
    - clear_offers/touch_updated_at: /state limpa empate/takeback e
      carimba updated_at; /claim_timeout só carimba; /move nenhum.
    - actor: quem recebe as moedas PvP (quem chamou a rota; no
      /state pode ser espectador, como antes).
    - bot_coin_user/bot_coin_is_white: no /state as moedas do bot vão
      para o jogador da partida (quem liquida pode ser espectador);
      em /move e /claim_timeout vão para quem chamou.
    - seal_user/seal_winner_colors: quem pode ganhar o selo nesta
      liquidacao (/state, /claim_timeout e, desde a Beta 349, o
      /move com bandeira antiga do bot ja caida -- antes esse caminho
      nao tentava o selo e a 3a vitoria so concedia numa proxima).
    - classic_bot_rating: /state e /move passavam ``bot_rating or 0``
      e /claim_timeout o valor cru; cada chamador segue passando o seu.
    - earned_coins junta PvP/bot (claim); bot_earned_coins isola o
      bot porque o /move historicamente devolve 0 no PvP (o retorno
      de award_pvp_coins era descartado lá) — preservado de propósito.

    Devolve dict com claimed=False quando a guarda (status 'active' +
    last_move_time lido) não casa: nada foi liquidado e o chamador
    relê/responde do jeito que já respondia. Cor fora da whitelist
    interna é bug do chamador: fail-closed, sem escrita nenhuma.
    """
    result = {'claimed': False, 'winner': None, 'reason': '',
              'earned_coins': 0, 'bot_earned_coins': 0,
              'missions_completed': [], 'rating_change': 0,
              'new_user_rating': None, 'classic_rating_change': 0}
    if flagged_color not in ('white', 'black'):
        return result
    winner, reason = check_timeout_fide(board, flagged_color)
    result['winner'] = winner
    result['reason'] = reason
    # Coluna só da whitelist acima; extras só de literais internos —
    # nenhum texto do cliente entra no SQL montado.
    flag_column = 'white_time' if flagged_color == 'white' else 'black_time'
    extras = ''
    if clear_offers:
        extras += ', draw_offered_by = NULL, takeback_requested_by = NULL'
    if touch_updated_at:
        extras += ', updated_at = CURRENT_TIMESTAMP'
    claimed = conn.execute(
        f"UPDATE games SET status = 'timeout', winner = ?, "
        f"termination_reason = ?, {flag_column} = 0{extras} "
        "WHERE CAST(id AS TEXT) = ? AND CAST(status AS TEXT) = 'active' "
        "AND COALESCE(last_move_time, -1) = COALESCE(?, -1)",
        (winner, reason, game_id, guard_last_move_time))
    if claimed.rowcount < 1:
        return result
    result['claimed'] = True
    if game_type == 'pvp':
        update_pvp_game_ratings(conn, white_user, black_user, winner,
                                game_id=game_id)
        result['earned_coins'] = award_pvp_coins(
            conn, game_id, white_user, black_user, winner,
            time_initial, time_increment, actor)
    # Beta 155 (300#44): fim contra bot nao mexe no rating online.
    result['missions_completed'] = update_bot_missions_for_result(
        conn, game_type, white_user, black_user, bot_rating,
        time_initial, time_increment, winner, 'timeout', history,
        game_id=game_id)
    result['classic_rating_change'] = update_classic_rating_result(
        conn, game_type, classic_mode, classic_bot_number,
        classic_bot_rating, white_user, black_user, winner,
        game_id=game_id)
    if game_type == 'bot' and winner:
        result['bot_earned_coins'] = award_bot_coins(
            conn, game_id, bot_coin_user, winner, bot_coin_is_white,
            time_initial, time_increment)
        result['earned_coins'] = result['bot_earned_coins']
        _flag_seal = seal_for_game_fields(bot_seal, classic_bot_number,
                                          classic_mode)
        if (seal_user is not None and winner in seal_winner_colors
                and _flag_seal
                and not _current_game_is_restored(conn, game_id)):
            award_bot_seal_if_earned(conn, seal_user, _flag_seal)
    return result


def _settle_expired_clock(conn, game_id: str, row, username: str):
    """Beta 72: relógio estourado do lado da vez antes de draw_offer/
    claim_draw/takeback.

    Antes, essas rotas processavam o pedido sem olhar o relógio: dava
    para aceitar empate/claim/voltar lance depois da bandeira cair,
    escapando do timeout. Agora, se o relógio de quem deve mover
    estourou (mesma graça do /move, via clock_expired), liquida o
    timeout pelo caminho guardado (status + last_move_time, rowcount)
    e devolve a resposta do estado encerrado. Sem bandeira, devolve
    None e o fluxo normal continua intacto.
    """
    if _as_text(row['status']) != 'active':  # Beta 102
        return None
    time_initial = _clamp_time_initial(row['time_initial'])
    last_move_time = row['last_move_time']
    turn = _effective_turn(row)  # Beta 100: BLOB/inválido cai para a vez do FEN
    if turn not in ('w', 'b'):
        return None
    clock = _capped_clock(row['white_time'] if turn == 'w' else row['black_time'], 0)  # Beta 118/121: ativa, texto=0
    _bot_flag = _recorded_bot_flag(
        _as_text(row['game_type']), _as_text(row['white_user']),
        _as_text(row['black_user']), _capped_clock(row['white_time'], 0),
        _capped_clock(row['black_time'], 0), time_initial)
    _repaired = _repair_future_last_move(conn, game_id, last_move_time)  # Beta 118
    if _repaired is not None:
        last_move_time = _repaired
    elapsed = max(0.0, time.time() - _epoch_seconds(last_move_time, time.time()))
    history = _normalize_history(row['history'])
    board = _safe_board(row['fen'], history)
    # Beta 115: posição já terminal (afogamento/mate/material) com
    # status 'active' liquida pelo resultado do tabuleiro, igual ao
    # /state (Beta 103) — antes estas rotas transformavam afogamento
    # em vitória por tempo de quem chamou draw/resign/claim/takeback.
    terminal = None
    # Beta 346 (juiz): bandeira gravada do bot caiu ANTES do mate/
    # terminal posterior -- liquida timeout, nao o tabuleiro.
    if _bot_flag is None and board is not None and board.is_game_over():
        _over, _status, _winner, _reason = check_fide_end_conditions(board)
        if _over:
            terminal = (_status, _winner, _reason)
    # Beta 346: mesma regra do claim/resgate -- na vez do bot, a
    # ausencia do jogador nao derruba a bandeira dele (so relogio
    # gravado <= 0, sem graca); humano/PvP pelo decorrido + graca.
    _bot_to_move = _as_text(row['game_type']) == 'bot' and (
        (turn == 'w' and str(_as_text(row['white_user'])).startswith('Bot:'))
        or (turn == 'b' and str(_as_text(row['black_user'])).startswith('Bot:')))
    _flagged_clock = (True if _bot_flag else
                      bot_clock_expired(clock) if _bot_to_move
                      else clock_expired(clock - elapsed))
    if terminal is None and (time_initial <= 0
                             or (not last_move_time and not _bot_flag)
                             or not _flagged_clock):
        return None
    if board is None:
        return jsonify({"error": "Registro da partida inconsistente; recarregue a página."}), 409
    white_user, black_user = _as_text(row['white_user']), _as_text(row['black_user'])  # Beta 101 (300#5): BLOB não casa username nas liquidações
    game_type = _as_text(row['game_type'])  # Beta 101
    time_increment = _clamp_time_increment(row['time_increment'])
    if terminal is not None:
        settle_status, winner, reason = terminal
    else:
        settle_status = 'timeout'
        _flagged_color = _bot_flag or ('white' if turn == 'w' else 'black')
        winner, reason = check_timeout_fide(board, _flagged_color)
    # Correcao final 346 (juiz): a coluna zerada e a de quem caiu --
    # _bot_flag e a COR ('white'/'black'); o truthy antigo zerava
    # white_time sempre que havia bandeira do bot, inclusive o
    # relogio do jogador (60 -> 0) com bot de pretas via resign/draw.
    flag_column = (('white_time' if _bot_flag == 'white' else 'black_time')
                   if _bot_flag else
                   ('white_time' if turn == 'w' else 'black_time')
                   ) if terminal is None else (
        'white_time' if turn == 'w' else 'black_time')
    claimed = conn.execute(
        f"UPDATE games SET status = ?, winner = ?, termination_reason = ?, "
        f"{flag_column} = {flag_column if terminal is not None else '0'}, draw_offered_by = NULL, takeback_requested_by = NULL, updated_at = CURRENT_TIMESTAMP "
        "WHERE CAST(id AS TEXT) = ? AND CAST(status AS TEXT) = 'active' AND COALESCE(last_move_time, -1) = COALESCE(?, -1)",
        (settle_status, winner, reason, game_id, last_move_time))
    if claimed.rowcount < 1:
        fresh = conn.execute(
            "SELECT status, winner, termination_reason FROM games WHERE CAST(id AS TEXT) = ?", (game_id,)).fetchone()
        if fresh:
            return jsonify({
                "error": _as_text(fresh['termination_reason']) or "A partida já encerrou ou mudou; recarregue a página.",  # Beta 101: BLOB derrubava o jsonify
                "success": False, "status": _as_text(fresh['status']), "winner": _as_text(fresh['winner']),
                "reason": _as_text(fresh['termination_reason']), "game_over": _as_text(fresh['status']) != 'active',
                "accepted": False, "earned_coins": 0, "missions_completed": [],
                "rating_change": 0, "new_rating": None, "classic_rating_change": 0}), 409
        return jsonify({"error": "Partida não encontrada."}), 404
    earned_coins = 0
    missions_completed = []
    rating_change, new_user_rating, classic_rating_change = 0, None, 0
    if game_type == 'pvp':
        update_pvp_game_ratings(conn, white_user, black_user, winner, game_id=game_id)
        earned_coins = award_pvp_coins(conn, game_id, white_user, black_user, winner,
                                       time_initial, time_increment, username)
    # Beta 155 (300#44): sem calibracao 1, o fim contra bot nao
    # mexe no rating online (era sempre (0, None) atras da flag).
    rating_change, new_user_rating = 0, None
    missions_completed = update_bot_missions_for_result(
        conn, game_type, white_user, black_user, _safe_int(row['bot_rating'], 0),
        time_initial, time_increment, winner, settle_status, history, game_id=game_id)  # Beta 115
    classic_rating_change = update_classic_rating_result(
        conn, game_type, _as_text(row['classic_mode']), _safe_int(row['classic_bot_number'], 0),  # Beta 100
        _safe_int(row['bot_rating'], 0), white_user, black_user, winner, game_id=game_id)
    if game_type == 'bot' and winner:
        bot_is_white = str(white_user).startswith('Bot:')
        player_user = black_user if bot_is_white else white_user
        paid = award_bot_coins(conn, game_id, player_user, winner,
                               not bot_is_white, time_initial, time_increment)
        earned_coins = paid if username == player_user else 0
        player_won = ((winner == 'white' and not bot_is_white)
                      or (winner == 'black' and bot_is_white))
        _expired_seal = seal_for_game_fields(
            row['bot_seal'], row['classic_bot_number'], row['classic_mode'])
        if player_won and _expired_seal and not _current_game_is_restored(conn, game_id):
            award_bot_seal_if_earned(conn, player_user, _expired_seal)
    return jsonify({
        "error": reason, "success": False, "status": settle_status, "winner": winner,  # Beta 115
        "reason": reason, "termination_reason": reason, "game_over": True,
        "accepted": False, "earned_coins": earned_coins,
        "missions_completed": missions_completed, "rating_change": rating_change,
        "new_rating": new_user_rating, "classic_rating_change": classic_rating_change}), 409


def _first_move_limit_seconds(game_type, rated, classic_mode, time_initial):
    """Beta 138 (500#187): limite do primeiro lance por contexto.

    Treino contra bot (sem rating/classico) nao aborta: ninguem
    espera do outro lado. Ritmo longo ganha folga (900+ -> 60 s,
    1800+ -> 120 s); o resto segue nos 20 s. None = sem auto-abort.
    """
    if _as_text(game_type) == 'bot' and not _safe_int(rated, 0) \
            and not _as_text(classic_mode):
        return None
    initial = _clamp_time_initial(time_initial)
    if initial >= GAME_FIRST_MOVE_LONGER_INITIAL_SECONDS:
        return GAME_FIRST_MOVE_LONGER_LIMIT_SECONDS
    if initial >= GAME_FIRST_MOVE_LONG_INITIAL_SECONDS:
        return GAME_FIRST_MOVE_LONG_LIMIT_SECONDS
    return float(FIRST_MOVE_LIMIT_SECONDS)


def first_move_seconds_left(history: list[dict], turn: str, last_move_time, status: str, fen=None, time_initial=None, limit_seconds='default'):
    """Seconds left for the side to move to play its first move, or None if not applicable."""
    if status != 'active' or not last_move_time or turn not in ('w', 'b'):
        return None
    # Beta 121: so lance com UCI valido prova movimento — dicts vazios
    # nao travam o auto-abort legitimo; FEN avancado prova movimento
    # mesmo com historico vazio (nao aborta partida ja jogada).
    valid = [item for item in history or []
             if isinstance(item, dict) and has_uci_format(item.get('uci') or '')]
    if any(item.get('turn') == turn for item in valid):
        return None
    plies = max(len(valid), _fen_plies(fen))
    # Beta 115: paridade — 2+ meios-lances = ambos ja moveram;
    # brancas a mover com 1+ lance = ja moveu.
    if plies >= 2 or (turn == 'w' and plies >= 1):
        return None
    # Beta 132 (500#108): ritmo personalizado menor que 20 s limita o
    # primeiro lance ao relogio real (10 s nao exibe 19 s restantes).
    if limit_seconds is None:
        return None  # Beta 138: contexto sem auto-abort (treino)
    if limit_seconds == 'default':
        _limit = float(FIRST_MOVE_LIMIT_SECONDS)
    else:
        try:
            _limit = float(limit_seconds)
        except (TypeError, ValueError, OverflowError):
            return None
        if not (_limit > 0) or _limit == float('inf'):
            return None
    try:
        _initial = float(time_initial)
    except (TypeError, ValueError):
        _initial = 0.0
    if 0 < _initial < _limit:
        _limit = _initial
    return _limit - max(0.0, time.time() - _epoch_seconds(last_move_time, time.time()))  # Beta 72; BLOB decodificado

def auto_abort_idle_game(conn, game_id: str, history: list[dict], turn: str, last_move_time, status: str, fen=None, clock_row=None) -> bool:
    """Abort (rating-neutral, not counted in the daily limit) when a first move takes over 20s."""
    # Ciclo 16 (latencia): a checagem de posicao terminal (abaixo,
    # Beta 121) desceu p/ depois de limite/left/relogio zerado —
    # antes reconstruia o tabuleiro inteiro a cada poll de 800 ms
    # (inclusive partida encerrada/longa, onde o resultado era
    # sempre "nao abortar": terminal retorna falso e nao-terminal
    # com 2+ meios-lances tem left None). So candidato real a
    # aborto paga a reconstrucao, e a precedencia "terminal
    # liquida pelo tabuleiro" segue a mesma.
    # Beta 315 (latencia): quem ja leu a linha da partida nesta requisicao
    # (o poll /state le _GAME_ROW_COLUMNS no topo, com as mesmas colunas)
    # passa a linha pronta e nao paga a releitura a cada 800 ms; sem ela,
    # a leitura segue como sempre foi.
    _clock_row = clock_row
    if _clock_row is None:
        _clock_row = conn.execute(
            "SELECT time_initial, white_time, black_time, game_type, rated, classic_mode FROM games "
            "WHERE CAST(id AS TEXT) = ?", (game_id,)).fetchone()
    _limit = (_first_move_limit_seconds(
        _clock_row['game_type'], _clock_row['rated'],
        _clock_row['classic_mode'], _clock_row['time_initial'])
        if _clock_row is not None else float(FIRST_MOVE_LIMIT_SECONDS))
    if _limit is None:
        return False  # Beta 138 (500#187): treino contra bot
    left = first_move_seconds_left(history, turn, last_move_time, status, fen,
                                   time_initial=(_clock_row['time_initial'] if _clock_row is not None else None),
                                   limit_seconds=_limit)  # Beta 132 (500#108); Beta 138
    if left is None or left > 0:
        return False
    # Beta 125: ritmo personalizado menor que 20s — o relogio cai antes
    # do limite do primeiro lance; abortar aqui (poll tardio) apagava a
    # bandeira e o rating, e o resultado dependia do instante do poll.
    # Relogio do lado a mover ja zerado: quem liquida e o timeout.
    if _clock_row is not None:  # Beta 132: linha ja lida acima
        _initial = _capped_clock(_clock_row['time_initial'], 0.0)
        _side_clock = _capped_clock(
            _clock_row['white_time'] if turn == 'w' else _clock_row['black_time'], 0.0)
        _elapsed = max(0.0, time.time() - _epoch_seconds(last_move_time, time.time()))
        if _initial > 0 and _side_clock - _elapsed <= 0:
            return False
    # Beta 121: posicao terminal liquida pelo tabuleiro
    # (mate/afogamento), o auto-abort nao preempta o fim real da
    # partida. Ciclo 16: so aqui, com candidato real (acima).
    if fen is not None:
        _board = _safe_board(fen, history)
        if _board is not None and _board.is_game_over():
            return False
    # Beta 54: a guarda por last_move_time impede que um poll antigo aborte
    # a partida depois que o primeiro lance já foi gravado por outra
    # requisição (reproduzido em test_beta54: poll calculava o aborto,
    # o lance commitava, e o UPDATE antigo encerrava a partida mesmo assim).
    cursor = conn.execute("""
        UPDATE games SET status = 'aborted', winner = 'aborted',
            termination_reason = ?,  -- Beta 138 (500#187): limite real no texto
            updated_at = CURRENT_TIMESTAMP
        WHERE CAST(id AS TEXT) = ? AND CAST(status AS TEXT) = 'active' AND COALESCE(last_move_time, -1) = COALESCE(?, -1)
    """, (f'Partida abortada automaticamente: primeiro lance não feito em {int(_limit)} segundos.',
          game_id, last_move_time))
    if cursor.rowcount < 1:
        return False
    conn.execute("DELETE FROM ranked_queue WHERE CAST(game_id AS TEXT) = ?", (game_id,))  # Beta 121: CAST
    return True

@game_bp.route('/game/<game_id>/abort', methods=['POST'])
@rate_limit(max_requests=GAME_ABORT_RATE_LIMIT, window_seconds=GAME_RATE_WINDOW_SECONDS)
def game_abort(game_id):
    # Beta 104 (MELHORIAS_300 #23): o convidado cria partida contra bot mas
    # não conseguia abortar a própria (401). A identidade de convidado vem
    # do cookie assinado (resolve_game_actor ignora nome digitado).
    """Aborta a partida antes de ela valer (sem mexer em rating). Acesso: participante, ou criador
    ainda aguardando; convidado dono da partida contra bot entra pelo cookie.
    """
    username = resolve_game_actor()  # sessão ou convidado do cookie (ignora nome digitado)
    if not username:
        return jsonify({"error": "Entre na sua conta para abortar uma partida."}), 401
    with get_db() as conn:
        begin_scoped_transaction(conn, f"game:{game_id}")
        row = conn.execute(
            f"SELECT {_GAME_ROW_COLUMNS} FROM games WHERE CAST(id AS TEXT) = ?", (game_id,)
        ).fetchone()
        if not row:
            return jsonify({"error": "Partida não encontrada."}), 404
        # Beta 135 (500#154): conta logada nao participante nao mascara
        # o convidado dono da partida contra bot.
        username = resolve_game_actor(row=row) or username
        # Beta 117: criador que nao e jogador nao aborta partida ativa de
        # terceiros; em 'waiting' sem os dois lados, o criador cancela.
        _players = (_as_text(row['white_user']), _as_text(row['black_user']))
        _creator_waiting = (username == _as_text(row['creator_user'])
                            and _as_text(row['status']) == 'waiting'
                            and not all(_players))
        if username not in _players and not _creator_waiting:
            return jsonify({"error": "Você não participa desta partida."}), 403
        # Beta 117: bandeira caida/posicao terminal liquida antes do abort
        # (abortar nao escapa da derrota por tempo).
        if _as_text(row['status']) == 'active':
            expired_response = _settle_expired_clock(conn, game_id, row, username)
            if expired_response:
                return expired_response
        if _as_text(row['status']) not in ('active', 'waiting'):  # Beta 102
            return jsonify({"error": "Esta partida já foi encerrada."}), 409
        # Beta 104 (MELHORIAS_300 #23): cancelar desafio 'waiting' é só
        # desistir de esperar — não consome a cota diária de abortos (só
        # partida ativa consome, como antes).
        consumes_quota = _as_text(row['status']) == 'active'
        my_turn_letter = 'w' if username == _as_text(row['white_user']) else ('b' if username == _as_text(row['black_user']) else None)
        # Beta 116: histórico sem 'turn' decide pela paridade (idem first_move).
        if my_turn_letter and _player_has_moved(_normalize_history(row['history']), my_turn_letter, _as_text(row['fen'])):  # Beta 121: FEN avancado nao escapa
            return jsonify({"error": "Não é possível abortar depois de fazer um lance."}), 409

        # Beta 69: a cota diária é POR USUÁRIO, mas a trava acima é por jogo
        # (game:{id}). No PostgreSQL, abortar dois jogos ao mesmo tempo lia
        # o mesmo "used" nas duas transações e os dois passavam — 8 abortos
        # no dia em vez de 7 (reproduzido em test_beta69 na sequência exata
        # de SQL). A trava comum user-games:{username} (a mesma do /create)
        # serializa a contagem entre jogos diferentes; a ordem game→user-games
        # é a mesma do join pelo link, sem ciclo.
        lock_user_games_pair(conn, username, username)
        used = conn.execute("""
            SELECT COUNT(*) AS used FROM game_aborts
            WHERE CAST(username AS TEXT) = ?
              AND julianday(CAST(aborted_at AS TEXT)) >= julianday('now', '-24 hours')  -- Beta 120: BLOB contava para sempre
              AND julianday(CAST(aborted_at AS TEXT)) <= julianday('now', '+5 seconds')  -- Beta 121: futuro nao consome cota
        """, (username,)).fetchone()['used']
        if consumes_quota and used >= GAME_ABORT_QUOTA_24H:
            return jsonify({"error": "Você já usou os 7 abortos das últimas 24 horas."}), 429

        if consumes_quota:
            conn.execute(
                "INSERT INTO game_aborts (game_id, username) VALUES (?, ?)",
                (game_id, username)
            )
        # Beta 57: se outro caminho já encerrou a partida entre a leitura e
        # aqui, o aborto não vale e a cota não é consumida (rollback desfaz
        # o INSERT acima).
        claimed_abort = conn.execute("""
            UPDATE games SET status = 'aborted', winner = 'aborted',
                termination_reason = 'Partida abortada por um participante.',
                updated_at = CURRENT_TIMESTAMP
            WHERE CAST(id AS TEXT) = ? AND CAST(status AS TEXT) IN ('active', 'waiting')
              AND COALESCE(last_move_time, -1) = COALESCE(?, -1)
        """, (game_id, row['last_move_time']))  # Beta 128 (500#156): guarda do auto-abort também no manual
        if claimed_abort.rowcount < 1:
            conn.rollback()
            return jsonify({"error": "Esta partida já foi encerrada."}), 409
        conn.execute("DELETE FROM ranked_queue WHERE CAST(game_id AS TEXT) = ?", (game_id,))  # Beta 121: CAST
        remaining = (GAME_ABORT_REMAINING_AFTER_CONSUME_BASE - used) if consumes_quota else (GAME_ABORT_QUOTA_24H - used)

    return jsonify({
        "success": True,
        "status": "aborted",
        "remaining": remaining,
        "reason": "Partida abortada."
    })

@game_bp.route('/game/<game_id>/rematch', methods=['POST'])
@rate_limit(max_requests=GAME_REMATCH_REQUEST_RATE_LIMIT, window_seconds=GAME_RATE_WINDOW_SECONDS)
def request_rematch(game_id):
    """Pede revanche de uma partida online encerrada. Acesso: logado com Google vinculado e
    participante da partida.
    """
    username = session.get('username')
    if not username:
        return jsonify({"error": "Entre na sua conta para solicitar uma revanche."}), 401
    with get_db() as conn:
        begin_scoped_transaction(conn, f"game:{game_id}")
        game = conn.execute(
            "SELECT white_user, black_user, game_type, status FROM games WHERE CAST(id AS TEXT) = ?",
            (game_id,)
        ).fetchone()
        if not game:
            return jsonify({"error": "Partida não encontrada."}), 404
        if username not in (_as_text(game['white_user']), _as_text(game['black_user'])):  # participante em BLOB casa
            return jsonify({"error": "Você não participou desta partida."}), 403
        # Torneio contra bots: sem revanche dentro do torneio (a
        # mensagem certa mesmo sem Google vinculado).
        if is_active_tournament_game(conn, game_id) or \
                is_active_online_tournament_game(conn, game_id):
            return jsonify({"error": "Não há revanche dentro do torneio. Volte ao torneio para a próxima partida."}), 409
        if not google_account_is_linked(conn, username):
            return jsonify({"error": "Para jogar online, conecte uma conta Google ao seu perfil.", "error_code": "google_required"}), 403
        if _as_text(game['game_type']) != 'pvp' or _as_text(game['status']) not in FINISHED_STATUSES:  # Beta 115 fail-closed
            return jsonify({"error": "A revanche só está disponível após uma partida online encerrada."}), 409

        opponent = _as_text(game['black_user']) if username == _as_text(game['white_user']) else _as_text(game['white_user'])
        if not opponent:
            return jsonify({"error": "Não foi possível identificar o adversário."}), 409
        # Ciclo 11 (adversarial P2): bloqueado pedia revanche e o
        # pedido ficava pendente p/ quem o bloqueou. Erro generico
        # (mesmo de adversario nao identificavel), sem revelar o
        # bloqueio a quem foi bloqueado.
        if block_between(conn, username, opponent):
            return jsonify({"error": "Não foi possível identificar o adversário."}), 409
        existing = conn.execute(
            "SELECT id, status, julianday(CAST(created_at AS TEXT)) < julianday('now', '-7 days') AS expired, "
            "CAST(responded_at AS TEXT) BETWEEN datetime('now', '-10 minutes') AND datetime('now', '+5 minutes') AS recently_declined "
            "FROM rematch_requests WHERE CAST(game_id AS TEXT) = ? AND CAST(requester AS TEXT) = ?",
            (game_id, username)
        ).fetchone()
        # Beta 128 (500#151): revanche recusada não reabre na hora —
        # cooldown de 10 min (mesma janela do desafio direto); data
        # ilegível/NULL não bloqueia para sempre.
        if existing and _as_text(existing['status']) == 'declined' and existing['recently_declined']:
            return jsonify({"error": "A revanche foi recusada há pouco. Aguarde alguns minutos."}), 429
        # Beta 72: pedido pendente expirado (>7d) é tratado como
        # inexistente: cai no UPDATE abaixo, que reabre resetando
        # created_at. Antes ele travava o re-pedido para sempre
        # (respondia "pending", mas o respond recusava por expirado).
        # Beta 121: created_at lixo (expired NULL) nao trava o re-pedido
        # para sempre — cai no UPDATE que reabre resetando created_at.
        if existing and _as_text(existing['status']) == 'pending' and existing['expired'] is not None and not existing['expired']:
            return jsonify({"success": True, "status": "pending", "message": "Aguardando resposta do adversário."})
        if existing:
            conn.execute("""
                UPDATE rematch_requests SET opponent = ?, status = 'pending',
                    new_game_id = NULL, created_at = CURRENT_TIMESTAMP, responded_at = NULL
                WHERE id = ?
            """, (opponent, existing['id']))
        else:
            conn.execute("""
                INSERT INTO rematch_requests (game_id, requester, opponent)
                VALUES (?, ?, ?)
            """, (game_id, username, opponent))

    return jsonify({"success": True, "status": "pending", "message": "Pedido de revanche enviado."})

@game_bp.route('/game/rematch/respond', methods=['POST'])
@rate_limit(max_requests=GAME_REMATCH_RESPOND_RATE_LIMIT, window_seconds=GAME_RATE_WINDOW_SECONDS)
def respond_rematch():
    """Aceita ou recusa um pedido de revanche pendente. Acesso: logado com Google vinculado e
    destinatario do pedido.
    """
    username = session.get('username')
    if not username:
        return jsonify({"error": "Entre na sua conta para responder à revanche."}), 401
    data = _json_dict(request.get_json(silent=True))  # Beta 95: corpo não-objeto não é 500
    request_id = parse_request_integer(data, 'request_id', -1)
    if request_id is None or request_id < 1 or not isinstance(data.get('accept'), bool):
        return jsonify({"error": "Resposta de revanche inválida."}), 400

    # Beta 60 (bug profundo): a trava era só por pedido (rematch:{id}) e o
    # aceite não conferia partida ativa. Com os dois pedidos cruzados
    # pendentes, aceitar os dois criava duas partidas ativas do mesmo par;
    # e aceitar já em outra partida ativa colocava o jogador em duas ao
    # mesmo tempo (o aceite de desafio direto já recusava esse caso).
    # Agora a trava é pelo PAR ordenado de jogadores, a conferência de
    # partida ativa roda dentro dela e o UPDATE final só vale sobre
    # 'pending' com rowcount (a partida criada volta atrás se não valer).
    with get_db() as conn:
        pair_row = conn.execute(
            "SELECT requester, opponent FROM rematch_requests WHERE id = ?",
            (request_id,)).fetchone()
    if not pair_row:
        return jsonify({"error": "Pedido de revanche não encontrado ou expirado."}), 404
    pair_first, pair_second = sorted((_as_text(pair_row['requester']), _as_text(pair_row['opponent'])))  # Beta 101 (300#15): NULL/BLOB no par levantava TypeError (500)

    with get_db() as conn:
        begin_scoped_transaction(conn, f"rematch-pair:{pair_first}:{pair_second}")
        if not google_account_is_linked(conn, username):
            return jsonify({"error": "Para jogar online, conecte uma conta Google ao seu perfil.", "error_code": "google_required"}), 403
        rematch = conn.execute("""
            -- Beta 154 (300#101): colunas explicitas do pedido (antes
            -- rr.* trazia coluna nova do schema sem ninguem decidir).
            SELECT rr.id, rr.game_id, rr.requester, rr.opponent, rr.status,
                   rr.new_game_id, rr.created_at, rr.responded_at,
                   g.white_user, g.black_user, g.time_initial, g.time_increment,
                   g.game_type, g.classic_mode, g.status AS game_status
            FROM rematch_requests rr
            JOIN games g ON CAST(g.id AS TEXT) = CAST(rr.game_id AS TEXT)
            WHERE rr.id = ? AND CAST(rr.opponent AS TEXT) = ? AND CAST(rr.status AS TEXT) = 'pending'
              AND julianday(CAST(rr.created_at AS TEXT)) >= julianday('now', '-7 days')
        """, (request_id, username)).fetchone()
        if not rematch:
            return jsonify({"error": "Pedido de revanche não encontrado ou expirado."}), 404
        if _as_text(rematch['game_type']) != 'pvp' or _as_text(rematch['game_status']) not in FINISHED_STATUSES:  # Beta 115 fail-closed
            return jsonify({"error": "A partida original ainda não foi encerrada."}), 409
        # Beta 121: o par do pedido precisa ser exatamente os jogadores
        # da partida original (pedido corrompido/adulterado nao cria
        # partida com terceiro nem troca um dos lados).
        if {_as_text(rematch['requester']), _as_text(rematch['opponent'])} != {
                _as_text(rematch['white_user']), _as_text(rematch['black_user'])}:
            return jsonify({"error": "Pedido de revanche inválido."}), 409

        if not data['accept']:
            declined = conn.execute(
                "UPDATE rematch_requests SET status = 'declined', responded_at = CURRENT_TIMESTAMP "
                "WHERE id = ? AND CAST(status AS TEXT) = 'pending'",
                (request_id,)
            )
            if declined.rowcount < 1:
                conn.rollback()
                return jsonify({"error": "Pedido de revanche não encontrado ou expirado."}), 404
            return jsonify({"success": True, "status": "declined"})

        # Ciclo 11: pedido criado antes do bloqueio nao vira partida
        # no aceite (recusar segue livre, acima). Mesmo 404 generico
        # de pedido inexistente/expirado.
        if block_between(conn, username, _as_text(rematch['requester'])):
            return jsonify({"error": "Pedido de revanche não encontrado ou expirado."}), 404
        # Beta 129 (500#152): aceite confere os DOIS lados — solicitante
        # que desvinculou/apagou entre pedido e aceite nao cria partida.
        if not google_account_is_linked(conn, _as_text(rematch['requester'])):
            return jsonify({"error": "Pedido de revanche não encontrado ou expirado."}), 404
        # Beta 68: trava comum do par (a mesma de todos os caminhos que
        # ativam partida PvP) antes da conferência de partida ativa.
        lock_user_games_pair(conn, pair_first, pair_second)
        active = conn.execute(
            "SELECT 1 FROM games WHERE CAST(status AS TEXT) = 'active' AND (CAST(white_user AS TEXT) IN (?, ?) OR CAST(black_user AS TEXT) IN (?, ?)) LIMIT 1",
            (username, _as_text(rematch['requester']), username, _as_text(rematch['requester']))
        ).fetchone()
        if active:
            return jsonify({"error": "Um dos jogadores já está em uma partida ativa."}), 409

        game_id = secrets.token_urlsafe(GAME_ID_TOKEN_BYTES)
        white_user, black_user = ((_as_text(rematch['white_user']), _as_text(rematch['black_user'])) if random.random() < GAME_COLOR_RANDOM_PROBABILITY
                                  else (_as_text(rematch['black_user']), _as_text(rematch['white_user'])))
        # A revanche é casual para impedir que pedidos consentidos virem rating farm.
        # Beta 81 (conferência 5x, passada 2): relógio negativo corrompido na
        # partida original viraria revanche com tempo negativo; limita a >= 0.
        # Beta 121: clamp de ritmo tambem na revanche (10..7200 / 0..60).
        rematch_time_initial = _clamp_time_initial(rematch['time_initial'])
        rematch_time_increment = _clamp_time_increment(rematch['time_increment'])
        # Beta 104 (MELHORIAS_300 #16): a revanche preserva o classic_mode da
        # partida original (Bermuda continua Bermuda, com liquidação no modo
        # certo); o rated segue 0 — revanche online continua casual.
        # Beta 120: classic_mode corrompido/desconhecido não é preservado
        # (viraria modo fantasma sem liquidação Bermuda válida): só modo
        # conhecido passa, o resto vira '' (online casual comum).
        rematch_classic_mode = _as_text(rematch['classic_mode'])
        if rematch_classic_mode not in CLASSIC_MODES:
            rematch_classic_mode = ''
        # Beta 166 (300#41/#95): INSERT unico. Os relogios da partida
        # original ja vem saneados acima (Beta 80/81: texto/NULL nao
        # derruba o aceite) e o classic_mode validado (Beta 120).
        insert_game(conn, game_id=game_id, white_user=white_user,
                    black_user=black_user,
                    creator_user=_as_text(rematch['requester']),
                    creator_color='random', game_type='pvp',
                    time_initial=rematch_time_initial,
                    time_increment=rematch_time_increment,
                    white_time=float(rematch_time_initial),
                    black_time=float(rematch_time_initial),
                    last_move_time=time.time(), status='active', rated=0,
                    classic_mode=rematch_classic_mode)
        claimed_rematch = conn.execute(
            "UPDATE rematch_requests SET status = 'accepted', new_game_id = ?, responded_at = CURRENT_TIMESTAMP "
            "WHERE id = ? AND CAST(status AS TEXT) = 'pending'",
            (game_id, request_id)
        )
        if claimed_rematch.rowcount < 1:
            conn.rollback()
            return jsonify({"error": "Pedido de revanche não encontrado ou expirado."}), 404

    return jsonify({"success": True, "status": "accepted", "game_id": game_id})

@game_bp.after_request
def attach_rating_summary(response):
    """Anexa o resultado de rating de quem está pedindo quando a partida já acabou."""
    try:
        if not response.is_json or response.status_code >= GAME_SERVER_ERROR_STATUS_MIN:
            return response
        game_id = (request.view_args or {}).get('game_id')
        if not game_id:
            return response
        payload = response.get_json(silent=True)
        if not isinstance(payload, dict):
            return response
        finished = bool(payload.get('game_over')) or payload.get('status') not in (None, 'active', 'waiting')
        username = session.get('username') or session.get('guest_username')
        username = str(username or '').strip()
        changed = False
        with get_db() as conn:
            # Torneio contra bots: partida vinculada avanca o torneio
            # aqui (funil unico pos-liquidacao, idempotente) e o
            # payload avisa a tela p/ esconder dica/voltar lance/
            # revanche e trocar o pos-partida por "Voltar ao torneio".
            tournament_info = tournament_for_game(conn, game_id)
            if tournament_info:
                if finished:
                    begin_scoped_transaction(
                        conn, f"tournament:{tournament_info['tournament_id']}")
                    payload['tournament'] = advance_tournament_for_game(
                        conn, game_id)
                else:
                    payload['tournament'] = {
                        'tournament_id': tournament_info['tournament_id'],
                        'status': tournament_info['tournament_status'],
                        'stage': tournament_info['stage'],
                    }
                changed = True
            else:
                # Beta 352: torneio online avanca no mesmo funil; o
                # payload marca online p/ a tela voltar a central
                # certa e esconder revanche/voltar lance.
                online_info = online_tournament_for_game(conn, game_id)
                if online_info:
                    if finished:
                        begin_scoped_transaction(
                            conn,
                            f"online-tournament:{online_info['tournament_id']}")
                        payload['tournament'] = \
                            advance_online_tournament_for_game(
                                conn, game_id)
                    else:
                        payload['tournament'] = {
                            'tournament_id': online_info['tournament_id'],
                            'status': online_info['tournament_status'],
                            'stage': online_info['stage'],
                            'online': True,
                        }
                    changed = True
            if finished and username:
                row = conn.execute("SELECT classic_mode FROM games WHERE CAST(id AS TEXT) = ?", (game_id,)).fetchone()
                prefer = 'bermuda' if row and _as_text(row['classic_mode']) else 'online'  # Beta 100
                summary = get_rating_summary(conn, game_id, username, prefer)
                if summary:
                    payload['rating_summary'] = summary
                    payload['rating_change'] = summary['delta']
                    payload['new_rating'] = summary['new_rating']
                    changed = True
        if changed:
            response.set_data(json.dumps(payload))
    except Exception:
        # Beta 136 (300#49): falha aqui nao derruba a resposta, mas
        # deixa rastro (antes era except pass silencioso).
        logger.warning("attach_rating_summary falhou", exc_info=True)
    return response

@game_bp.route('/game/active', methods=['GET'])
@rate_limit(max_requests=GAME_ACTIVE_RATE_LIMIT, window_seconds=GAME_RATE_WINDOW_SECONDS)
def game_active():
    """Partida ativa mais recente do jogador logado (para retomar após recarregar a página ou religar o servidor). Acesso: logado; so as proprias partidas."""
    username = session.get('username')
    with get_db() as conn:
        # Beta 330 (latencia): nome/capa/moldura atuais do oponente
        # vem na propria SELECT como subconsultas escalares com
        # LIMIT 1 (mesmo padrao das Betas 322/329) — era um
        # player_identities separado por chamada ao retomar (a cada
        # carga de pagina com partida ativa). O oponente e o outro
        # lado da partida (CASE branco/preto); sem linha em users
        # (conta apagada/bot) a subconsulta devolve NULL e o payload
        # cai p/ o username/sem capa, igual ao fallback de sempre.
        rows = conn.execute(
            "SELECT id, white_user, black_user, game_type, time_initial, time_increment, turn, fen, history, "
            "(SELECT display_name FROM users WHERE CAST(username AS TEXT) = CAST(CASE WHEN CAST(games.white_user AS TEXT) = ? THEN games.black_user ELSE games.white_user END AS TEXT) LIMIT 1) AS opp_name, "
            "(SELECT active_banner FROM users WHERE CAST(username AS TEXT) = CAST(CASE WHEN CAST(games.white_user AS TEXT) = ? THEN games.black_user ELSE games.white_user END AS TEXT) LIMIT 1) AS opp_banner, "
            "(SELECT active_frame FROM users WHERE CAST(username AS TEXT) = CAST(CASE WHEN CAST(games.white_user AS TEXT) = ? THEN games.black_user ELSE games.white_user END AS TEXT) LIMIT 1) AS opp_frame "
            "FROM games WHERE CAST(status AS TEXT) = 'active' AND (CAST(white_user AS TEXT) = ? OR CAST(black_user AS TEXT) = ?) "
            "ORDER BY (CAST(updated_at AS TEXT) IS NULL) ASC, CAST(updated_at AS TEXT) DESC, "  # Ciclo 10: NULL por ultimo como no SQLite (PG poe primeiro no DESC e cortava a datada)
            "(CAST(created_at AS TEXT) IS NULL) ASC, CAST(created_at AS TEXT) DESC LIMIT 3",  # Beta 120: BLOB não bagunça a ordem
            (username, username, username, username, username)
        ).fetchall()
        # Beta 330 (latencia): a leitura separada de identidades
        # saiu de vez — nome/capa/moldura do oponente ja vem na
        # SELECT acima (a Beta 311 ja tinha posto as identidades na
        # mesma conexao; agora e o mesmo statement).
    # Beta 89: tempos crus vazavam texto corrompido ao retomar a partida.
    # Beta 93: opponent/game_type em BLOB decodificam em vez de 500 no jsonify.
    # Beta 116: turn corrompido ('x') invertia your_turn; a vez
    # efetiva cai para o FEN e, sem FEN válido, your_turn é False.
    games = []
    for r in rows:
        effective_turn = _effective_turn(r)
        _opponent = _as_text(r['black_user']) if _as_text(r['white_user']) == username else _as_text(r['white_user'])
        games.append({
            "game_id": _as_text(r['id']),
            "opponent": _opponent,
            # Beta 294/330: nome/capa/moldura atuais do oponente ao
            # retomar, ja resolvidos na SELECT (fallback p/ o
            # username quando nao ha linha em users).
            "opponent_display_name": _as_text(r['opp_name']) or _opponent,
            "opponent_banner": _as_text(r['opp_banner']),
            "opponent_frame": _as_text(r['opp_frame']),  # Beta 294
            "game_type": _as_text(r['game_type']), "time_initial": _clamp_time_initial(r['time_initial'], GAME_PAYLOAD_DEFAULT_TIME_INITIAL_SECONDS),
            "time_increment": _clamp_time_increment(r['time_increment'], GAME_PAYLOAD_DEFAULT_TIME_INCREMENT_SECONDS),  # Beta 121: clamp
            "your_turn": (effective_turn == 'w') == (_as_text(r['white_user']) == username)
            if effective_turn in ('w', 'b') else False})
    return jsonify({"game_id": games[0]['game_id'] if games else None, "games": games})


# Beta 138 (500#216): restore deriva da fonte unica de constants.
RESTORE_OFFICIAL_RATINGS = OFFICIAL_BOT_RATINGS
RESTORE_BOT_NAMES = OFFICIAL_BOT_NAMES


@game_bp.route('/game/restore', methods=['POST'])
@rate_limit(max_requests=GAME_RESTORE_RATE_LIMIT, window_seconds=GAME_RATE_WINDOW_SECONDS)
def game_restore():
    """Recria uma partida contra bot a partir do que o navegador guardou (localStorage).

    Serve para quando o servidor perdeu os dados. Tudo é revalidado aqui: o bot e o rating vêm das tabelas
    do servidor, a lista de lances precisa ser uma sequência legal a partir da posição inicial, e a partida
    restaurada é marcada como `restored` (não altera rating, moedas, missões nem selos).

    Acesso: logado; recria so partida contra bot da propria conta, revalidada no servidor.
    """
    username = session.get('username')
    data = _json_dict(request.get_json(silent=True))  # Beta 95: corpo não-objeto não é 500
    history_uci = data.get('history')
    bot_number = parse_request_integer(data, 'bot_number', 0)
    time_control = _text_field(data.get('time_control', ''))
    color = data.get('color')
    if (not username or not isinstance(history_uci, list) or len(history_uci) > GAME_RESTORE_MAX_HISTORY_ITEMS
            or color not in ('white', 'black') or not is_preset_time_control(time_control)
            or not all(has_uci_format(move) for move in history_uci)):
        return jsonify({"error": "Dados da partida inválidos."}), 400
    if bot_number is None or not (1 <= bot_number <= GAME_BOT_OFFICIAL_MAX_NUMBER or GAME_BOT_BONUS_MIN_NUMBER <= bot_number <= CLASSIC_BOT_NUMBER_MAX):
        return jsonify({"error": "Bot inválido para restaurar."}), 400

    board = chess.Board()
    history = []
    for move_uci in history_uci:
        move = chess.Move.from_uci(move_uci.lower())
        if not board.is_legal(move):
            return jsonify({"error": "Sequência de lances inválida."}), 400
        history.append({"uci": move_uci.lower(), "san": board.san(move), "turn": 'w' if board.turn == chess.WHITE else 'b'})
        board.push(move)
    if board.is_game_over():
        return jsonify({"error": "A partida já terminou."}), 400

    time_initial, time_increment = (int(part) for part in time_control.split(',', 1))
    # Beta 104 (MELHORIAS_300 #22): relógio bool (True virava 1.0) e zero com
    # partida cronometrada eram aceitos e o piso de 5 s ressuscitava quem já
    # tinha bandeira caída. Agora: bool/não-finito/<=0 (com relógio) é 400 e
    # o valor válido é preservado como veio (sem piso que infla o tempo).
    # Beta 133 (500#432): teto fisico por lado = inicial + incremento
    # x lances daquele lado (historico ja validado). O teto antigo
    # (2x inicial + 60) aceitava 80s num ritmo 10+0 sem nenhum lance.
    _plies = {'w': 0, 'b': 0}
    for _entry in history:
        _plies[_entry['turn']] = _plies.get(_entry['turn'], 0) + 1
    def _restore_clock(key, side):
        raw = data.get(key, time_initial)
        if isinstance(raw, bool):
            raise ValueError('Relógio booleano')
        value = float(raw)
        if value != value or value in (float('inf'), float('-inf')):
            raise ValueError('Relógio não finito')
        if time_initial > 0 and value <= 0:
            raise ValueError('Relógio zerado com partida cronometrada')
        if time_initial <= 0:
            return value
        return min(value, float(time_initial) + float(time_increment) * _plies.get(side, 0))
    try:
        white_time = _restore_clock('white_time', 'w')
        black_time = _restore_clock('black_time', 'b')
    except (TypeError, ValueError, OverflowError):  # Beta 82: int gigante do corpo
        return jsonify({"error": "Relógios inválidos."}), 400
    # Beta 346: o snapshot manda saved_at (ms do navegador); o tempo
    # desde que ele foi guardado sai do relogio de quem estava na vez
    # (qualquer lado), em vez de ressuscitar relogio velho. Na vez do
    # bot o desconto tem teto de 12 s (Beta 295/298: ausencia longa
    # nao e pensamento do bot; ele paga o pensamento real abaixo).
    # Zerou no desconto = bandeira caida: nao restaura partida morta.
    _saved_at_ms = data.get('saved_at')
    if time_initial > 0:
        # Beta 346 (juiz): saved_at numerico, finito e nao-futuro e
        # obrigatorio -- sem ele (ou forjado no futuro) o desconto da
        # idade era pulado e relogio velho ressuscitava. Recusa com
        # o que fazer, sem restaurar partida morta. Correcao final
        # (juiz): relogio do celular adiantado poucos segundos nao
        # mata o restore -- tolerancia de 120 s no futuro, com a
        # idade clampada em 0 abaixo; alem disso segue recusando.
        _now_ms = time.time() * 1000.0
        if (isinstance(_saved_at_ms, bool)
                or not isinstance(_saved_at_ms, (int, float))
                or _saved_at_ms != _saved_at_ms
                or _saved_at_ms in (float('inf'), float('-inf'))
                or float(_saved_at_ms) <= 0
                or float(_saved_at_ms) > _now_ms + 120000.0):
            return jsonify({"error": "Não deu para restaurar: o registro salvo está sem horário válido. Comece uma partida nova."}), 400
        _snapshot_age = max(0.0, time.time() - float(_saved_at_ms) / 1000.0)
        _restore_turn = 'w' if len(history) % 2 == 0 else 'b'
        _bot_side = 'b' if color == 'white' else 'w'
        if _restore_turn == _bot_side:
            _snapshot_age = min(_snapshot_age, 12.0)
        if _restore_turn == 'w':
            white_time -= _snapshot_age
        else:
            black_time -= _snapshot_age
        if white_time <= 0 or black_time <= 0:
            return jsonify({"error": "A partida já terminou."}), 400

    if bot_number <= GAME_BOT_OFFICIAL_MAX_NUMBER:
        bot_rating, bot_name, seal = RESTORE_OFFICIAL_RATINGS[bot_number], RESTORE_BOT_NAMES[bot_number], ''
    else:
        bot_name, bot_rating = CLASSIC_BONUS_BOTS[bot_number - GAME_BOT_BONUS_MIN_NUMBER]
        seal = ''

    # Beta 60 (bug profundo): a conferência "já tem partida ativa" e o
    # INSERT rodavam sem trava — dois restores simultâneos (duplo toque,
    # retry em rede ruim) passavam os dois na conferência e criavam duas
    # partidas restauradas. O lance do bot é calculado FORA de qualquer
    # transação (segurar escrita durante o Stockfish era a pendência
    # conhecida) e a conferência é refeita, sob trava por usuário, junto
    # do INSERT. A leitura rápida antes do lance do bot é só um atalho
    # para não gastar o motor quando já existe partida ativa.
    with get_db() as conn:
        already_active = conn.execute(
            "SELECT 1 FROM games WHERE CAST(status AS TEXT) = 'active' AND (CAST(white_user AS TEXT) = ? OR CAST(black_user AS TEXT) = ?)", (username, username)
        ).fetchone()
    if already_active:
        return jsonify({"error": "Você já tem uma partida em andamento."}), 409

    # Beta 138 (500#102/#103): restore nao e oraculo — posicao igual
    # ou a 1 lance de partida ativa que vale algo (de qualquer
    # conta) nao restaura nem ganha lance de bot. Abertura de ate
    # 2 meios-lances e teoria publica e segue liberada.
    _restore_plies = len(history)
    if _restore_plies > GAME_RESTORE_PUBLIC_THEORY_MAX_PLIES:
        with get_db() as conn:
            if _analysis_blocked(conn, username, board) or \
                    _near_active_valuable(conn, board):
                return jsonify({"error": "Análise de posição indisponível durante partida ativa online, ranqueada ou clássica."}), 409

    bot_label = f"Bot: {bot_name}"
    white_user, black_user = (username, bot_label) if color == 'white' else (bot_label, username)
    turn = 'w' if board.turn == chess.WHITE else 'b'
    player_turn = 'w' if color == 'white' else 'b'
    if turn != player_turn:
        # O bot estava pensando quando os dados se perderam: ele joga agora.
        # Volta do juiz 348 (J1): devolve a conexao da requisicao
        # antes do pensamento; rechecagem e INSERT abrem outra.
        release_request_db()
        bot_think_start = time.time()
        try:
            # Beta 72/77: motor ocupado/inválido -> 503; sem relógio o
            # bot pensa normal em vez de jogar ao toque.
            bot_uci, bot_think_ms = _validated_bot_result(board, _bot_move_strict(
                board, bot_rating,
                remaining_time=(white_time if turn == 'w' else black_time) if time_initial > 0 else None))
        except RuntimeError as _exc:
            # Beta 290: restore de bot fraco sem motor, lance legal.
            if bot_rating >= 1320 or not _engine_unavailable(_exc) or not list(board.legal_moves):
                return jsonify({"error": "O motor de xadrez está temporariamente indisponível."}), 503
            bot_uci = random.choice(list(board.legal_moves)).uci()
            bot_think_ms = 0
        if bot_uci:
            bot_move = chess.Move.from_uci(bot_uci)
            if time_initial > 0:
                elapsed = _bot_clock_elapsed(bot_think_start, bot_think_ms)  # Beta 289 (500#110)
                # Beta 346: pensamento alem do relogio = bandeira, sem
                # max(0,...)+incremento ressuscitando o bot no restore.
                _bot_left = (white_time if turn == 'w' else black_time) - elapsed
                if bot_clock_expired(_bot_left):
                    return jsonify({"error": "A partida já terminou."}), 400
                if turn == 'w':
                    white_time = _bot_left + time_increment
                else:
                    black_time = _bot_left + time_increment
            history.append({"uci": bot_uci, "san": board.san(bot_move), "turn": turn,
                            "white_time": round(white_time, GAME_HISTORY_CLOCK_DECIMALS),
                            "black_time": round(black_time, GAME_HISTORY_CLOCK_DECIMALS)})
            board.push(bot_move)
            # Beta 63: se o lance do bot que estava pendente encerra a
            # partida (mate do exemplo clássico f3/e5/g4/Qh4), restaurar
            # criaria a partida como 'active' numa posição terminal, sem
            # lance legal para o jogador. Mesma recusa da conferência
            # inicial, agora também depois do lance do bot.
            if board.is_game_over():
                return jsonify({"error": "A partida já terminou."}), 400
            turn = 'w' if board.turn == chess.WHITE else 'b'

    # Beta 138 (500#102): recheca apos o pensamento do bot (partida
    # que vale algo criada durante o calculo nao recebe o restore),
    # fora da transacao de escrita para nao segurar trava varrendo.
    if _restore_plies > GAME_RESTORE_PUBLIC_THEORY_MAX_PLIES:
        with get_db() as conn:
            if _near_active_valuable(conn, board):
                return jsonify({"error": "Análise de posição indisponível durante partida ativa online, ranqueada ou clássica."}), 409

    with get_db() as conn:
        begin_scoped_transaction(conn, f"user-games:{username}")
        # Beta 144 (300#36): so existencia importa aqui.
        user = conn.execute("SELECT 1 FROM users WHERE CAST(username AS TEXT) = ?", (username,)).fetchone()
        if not user:
            return jsonify({"error": "Conta não encontrada."}), 404
        existing = conn.execute(
            "SELECT 1 FROM games WHERE CAST(status AS TEXT) = 'active' AND (CAST(white_user AS TEXT) = ? OR CAST(black_user AS TEXT) = ?)", (username, username)
        ).fetchone()
        if existing:
            return jsonify({"error": "Você já tem uma partida em andamento."}), 409

        game_id = secrets.token_urlsafe(GAME_ID_TOKEN_BYTES)
        # Beta 166 (300#41/#95): INSERT unico (core/db.insert_game).
        insert_game(conn, game_id=game_id, white_user=white_user,
                    black_user=black_user, creator_user=username,
                    creator_color=color, game_type='bot',
                    time_initial=time_initial, time_increment=time_increment,
                    white_time=white_time, black_time=black_time,
                    last_move_time=time.time(), fen=board.fen(),
                    history=json.dumps(history), turn=turn, status='active',
                    bot_number=bot_number, bot_rating=bot_rating,
                    bot_seal=seal, restored=1)
    return jsonify({"success": True, "game_id": game_id})


@game_bp.route('/game/<game_id>/state', methods=['GET'])
@rate_limit(max_requests=GAME_STATE_RATE_LIMIT, window_seconds=GAME_RATE_WINDOW_SECONDS)
def game_state(game_id):
    """Estado atual da partida para jogar ou assistir (polling). Acesso: participante (conta ou
    convidado dono contra bot) e criador aguardando; qualquer logado assiste partida nao
    aguardando; anonimo de fora recebe 404.
    """
    with get_db() as conn:
        authenticated_user = session.get('username')
        row = conn.execute(f"SELECT {_GAME_ROW_COLUMNS} FROM games WHERE CAST(id AS TEXT) = ?", (game_id,)).fetchone()
        if not row:
            return jsonify({"error": "Partida não encontrada."}), 404
        # Beta 135 (500#154): ator a partir da linha ja lida (poll sem
        # query extra); convidado dono nao some atras da conta logada.
        current_user = resolve_game_actor(row=row)

        gid = _as_text(row['id'])  # Beta 117: id BLOB nao derruba jsonify
        white_user = _as_text(row['white_user'])  # Beta 102: participante em BLOB não casava
        black_user = _as_text(row['black_user'])
        creator_user = _as_text(row['creator_user'])
        creator_color = _as_text(row['creator_color'])
        game_type = _as_text(row['game_type'])  # Beta 100: textos decodificados na escrita
        # Beta 72: NULL/corrompido em relógios e ratings não vira 500.
        time_initial = _clamp_time_initial(row['time_initial'])
        time_increment = _clamp_time_increment(row['time_increment'])
        # Beta 121: ativa + relogio texto/NULL = 0 (nao ressuscita cheio).
        _state_clock_default = 0 if _as_text(row['status']) == 'active' else time_initial
        white_time = _capped_clock(row['white_time'], _state_clock_default)
        black_time = _capped_clock(row['black_time'], _state_clock_default)
        raw_last_move_time = row['last_move_time']  # valor cru: casa na guarda mesmo em BLOB
        last_move_time = _epoch_seconds(raw_last_move_time, 0) or None
        # Beta 93: textos da partida em BLOB decodificam na leitura — crus
        # derrubavam o /state com 500 a cada poll de 800 ms (tela morta).
        fen = _as_text(row['fen'])
        history = _normalize_history(row['history'])
        turn = _as_text(row['turn'])
        raw_turn_text = turn  # Beta 117: guarda do resgate casa o valor cru
        _eff_turn = _effective_turn(row)  # Beta 103 (300#21): 'x'/BLOB não pode pular timeout nem ir ao payload
        if _eff_turn:
            turn = _eff_turn
        status = _as_text(row['status'])
        initial_status = status  # Beta 103 (300#6): para recalcular display_ratings se ESTE poll liquidar
        # Beta 121: reparo de last_move_time so DEPOIS da autorizacao
        # de participante/amigo (GET anonimo 403 sem escrever no banco).
        winner = _as_text(row['winner']) or None
        termination_reason = _as_text(row['termination_reason']) or None
        bot_number = _safe_int(row['bot_number'], 0)
        bot_rating = _safe_int(row['bot_rating'], 0)
        classic_mode = _as_text(row['classic_mode'])  # Beta 93: BLOB não derruba o /state
        classic_bot_number = _safe_int(row['classic_bot_number'], 0)
        bot_seal = seal_for_game_fields(row['bot_seal'], row['classic_bot_number'], row['classic_mode'])  # Beta 349: Bermuda antigo sem bot_seal deriva o selo
        rated = _safe_int(row['rated'], 0)  # Beta 89: texto '0' não conta como ranqueada
        # Beta 351: assistida/restaurada nao liquida Bermuda (previsao fora).
        _rating_blocked = bool(_safe_int(row['assisted'], 0) or _safe_int(row['restored'], 0)
                               or _as_text(row['assisted']).strip().lower() in ('true', 'yes', 'sim')
                               or _as_text(row['restored']).strip().lower() in ('true', 'yes', 'sim'))
        draw_offered_by = _as_text(row['draw_offered_by']) or None  # Beta 93
        takeback_requested_by = _as_text(row['takeback_requested_by']) or None  # Beta 168 (300#51): coluna garantida
        missions_completed = []
        rating_change = 0
        new_user_rating = None
        classic_rating_change = 0
        opponent_country = ''
        opponent_avatar = ''
        _opp_avatar_done = False  # Beta 307: foto do adversario resolvida pelo hash gravado
        _opp_avatar_hash_final = ''
        # Beta 294: nome/capa ATUAIS dos dois lados (o cabecalho da
        # partida mostrava o username cru = nome velho apos renomear;
        # a capa nao aparecia). Uma consulta em lote p/ os dois, no
        # lugar da consulta que ja existia so p/ o oponente: o poll
        # nao ganha consulta nova.
        white_display_name = white_user
        black_display_name = black_user
        white_banner = ''
        black_banner = ''
        white_frame = ''  # Beta 294: moldura do avatar no cabecalho
        black_frame = ''
        white_name_effect = ''  # Beta 358: nome colorido
        black_name_effect = ''
        white_piece_skin = ''  # Ciclo 2: skin de pecas do dono da cor
        black_piece_skin = ''
        opponent_display_name = ''
        opponent_banner = ''
        opponent_frame = ''
        display_ratings = None

        # Beta 134 (500#143/#192): autorizacao (participante/amigo, 403)
        # ANTES de buscar avatar/pais do adversario e de describe_ratings:
        # quem nao pode assistir nao dispara essas leituras. Payload de
        # participante/amigo inalterado.
        # Beta 72: o criador de um desafio 'waiting' (white/black ainda
        # NULL no sorteio de cor) é participante do próprio desafio.
        is_participant = (bool(current_user) and current_user in (white_user, black_user)) or (  # Beta 99: visitante (None) não é participante de lado NULL
            status == 'waiting' and bool(current_user) and current_user == creator_user)
        if not is_participant:
            # Beta 159 (500#142, decisao de Gabriel): espectador
            # livre — qualquer pessoa logada assiste qualquer
            # partida, sem amizade. Encerrada tambem responde para
            # o poll final de quem estava assistindo nao quebrar.
            # 'waiting' segue so do criador (desafio nao e vitrine)
            # e anonimo nao assiste (sem conta, sem estado).
            if not authenticated_user or status == 'waiting':
                # Mesmo 404 de inexistente (500#145): anonimo e
                # terceiro em 'waiting' nao distinguem a partida.
                return jsonify({"error": "Partida não encontrada."}), 404
        # Beta 327 (latencia): linhas ja lidas neste poll p/ o
        # describe_ratings inicial (nome/capa dos dois lados e, no
        # Bermuda, os perfis dos dois) — reusar dispensa as releituras
        # de rating a cada 800 ms. So vale ate a 1a chamada e so com
        # exatamente 0/1 linha por conta (gemeo volta ao legado);
        # as chamadas pos-liquidacao seguem releendo frescas.
        _pair_factor = None  # Beta 351: antifarm pronto do cabecalho
        _pre_user = RATING_PRE_NOT_READ
        _pre_opp_user = RATING_PRE_NOT_READ
        _pre_profile = RATING_PRE_NOT_READ
        _pre_opp_profile = RATING_PRE_NOT_READ
        if game_type == 'bot':
            opponent_country = (
                classic_bot_country(classic_bot_number or bot_number) if (classic_bot_number or bot_number > GAME_BOT_OFFICIAL_MAX_NUMBER)
                else OFFICIAL_BOT_COUNTRIES.get(bot_number, '')
            )
        if game_type != 'bot':
            # Partida entre jogadores: bandeira/avatar do adversario
            # (pais da conta Google dele) + nome/capa atuais dos dois
            # lados, numa consulta so. Espectador tambem recebe os
            # dois (o topo mostra os dois nomes clicaveis).
            opponent_name = black_user if current_user == white_user else white_user
            # Beta 307: a consulta dos dois lados le so o avatar_hash
            # gravado (16 chars) em vez dos dois blobs — o poll da
            # partida e a chamada mais quente do jogo e so a foto do
            # adversario volta no payload. A foto dele so e lida na
            # fase 2 abaixo, quando o cliente nao a tem igual a
            # gravada (primeiro poll, troca de foto, hash legado).
            # Beta 327: rating/calib2_games entram nesta mesma SELECT
            # (sem SQL novo) para o describe_ratings inicial reusar.
            # Ciclo 4: rating/calib da CLASSE (online_profiles) como
            # subqueries escalares nesta mesma leitura — o
            # describe_ratings fazia +1 SELECT por poll do jogador
            # (o poll mais quente). Escalar com LIMIT 1 nao duplica
            # gemea TEXT+BLOB do perfil nem muda _by_user; sem
            # perfil (ou fora de PvP online, modo '') volta NULL +
            # presente=0, o mesmo fallback-espelho de antes.
            _state_online_mode = (
                online_class_mode(time_initial, time_increment)
                if game_type == 'pvp' and not classic_mode else '')
            # Beta 351: contagem antifarm do par (previsao de rating)
            # como subquery escalar nesta mesma leitura — o poll
            # ranqueado nao ganha SQL novo. Mesma regra de
            # _pair_settlements_last_day (24h, partida atual fora).
            _pair_sql = (
                "(SELECT COUNT(*) FROM (SELECT CAST(r.game_id AS TEXT) AS gid "
                "FROM game_rating_results r "
                "JOIN games g ON CAST(g.id AS TEXT) = CAST(r.game_id AS TEXT) "
                "WHERE CAST(r.kind AS TEXT) = 'online' "
                "AND CAST(r.username AS TEXT) IN (?, ?) "
                "AND CAST(r.game_id AS TEXT) <> ? "
                "AND ((CAST(g.white_user AS TEXT) = ? AND CAST(g.black_user AS TEXT) = ?) "
                "OR (CAST(g.white_user AS TEXT) = ? AND CAST(g.black_user AS TEXT) = ?)) "
                "AND (datetime(CAST(r.created_at AS TEXT)) IS NULL "
                "OR datetime(CAST(r.created_at AS TEXT)) > datetime('now', '+5 minutes') "
                "OR datetime(CAST(r.created_at AS TEXT)) >= datetime('now', '-1 day')) "
                "GROUP BY CAST(r.game_id AS TEXT)) AS pair_games) AS pair_settlements, "
                if rated and _state_online_mode else "0 AS pair_settlements, ")
            _pair_params = ((white_user, black_user, game_id,
                             white_user, black_user, black_user, white_user)
                            if rated and _state_online_mode else ())
            _id_rows = conn.execute(
                "SELECT id, username, display_name, active_banner, active_frame, active_name_effect, active_piece_skin, country_code, avatar_hash, rating, calib2_games, "
                + _pair_sql +
                "(SELECT op.rating FROM online_profiles op WHERE CAST(op.username AS TEXT) = CAST(users.username AS TEXT) AND CAST(op.mode AS TEXT) = ? LIMIT 1) AS online_rating, "
                "(SELECT op.calib2_games FROM online_profiles op WHERE CAST(op.username AS TEXT) = CAST(users.username AS TEXT) AND CAST(op.mode AS TEXT) = ? LIMIT 1) AS online_calib2_games, "
                "CAST(EXISTS (SELECT 1 FROM online_profiles op WHERE CAST(op.username AS TEXT) = CAST(users.username AS TEXT) AND CAST(op.mode AS TEXT) = ?) AS INTEGER) AS online_profile_present "
                "FROM users WHERE CAST(username AS TEXT) IN (?, ?)",
                _pair_params + (_state_online_mode, _state_online_mode,
                 _state_online_mode, white_user, black_user)).fetchall()
            if _id_rows and rated and _state_online_mode:
                _pair_factor = pair_rating_factor(
                    _id_rows[0]['pair_settlements'])
            _by_user = {_as_text(r['username']): r for r in _id_rows}
            # Beta 327: reuso so com 0/1 linha por conta — com gemeo
            # (2+ linhas do mesmo username) o mapa fica com a ultima e
            # o fetchone legado com a primeira; nesse caso raro quem
            # chama volta ao SELECT separado de sempre.
            _id_counts = {}
            for _r in _id_rows:
                _k = _as_text(_r['username'])
                _id_counts[_k] = _id_counts.get(_k, 0) + 1
            if _id_counts.get(current_user, 0) <= 1:
                _pre_user = _by_user.get(current_user)
            _opp_name_pre = black_user if current_user == white_user else white_user
            if _id_counts.get(_opp_name_pre, 0) <= 1:
                _pre_opp_user = _by_user.get(_opp_name_pre)
            if classic_mode:
                _prof_rows = conn.execute(
                    "SELECT username, rating, calib2_games FROM classic_profiles "
                    "WHERE CAST(username AS TEXT) IN (?, ?) AND CAST(mode AS TEXT) = ?",
                    (white_user, black_user, classic_mode)).fetchall()
                _prof_by_user = {_as_text(r['username']): r for r in _prof_rows}
                _prof_counts = {}
                for _r in _prof_rows:
                    _k = _as_text(_r['username'])
                    _prof_counts[_k] = _prof_counts.get(_k, 0) + 1
                if _prof_counts.get(current_user, 0) <= 1:
                    _pre_profile = _prof_by_user.get(current_user)
                if _prof_counts.get(_opp_name_pre, 0) <= 1:
                    _pre_opp_profile = _prof_by_user.get(_opp_name_pre)
            _w = _by_user.get(white_user)
            _b = _by_user.get(black_user)
            if _w:
                white_display_name = _as_text(_w['display_name']) or white_user
                white_banner = _as_text(_w['active_banner'])
                white_frame = _as_text(_w['active_frame'])
                white_name_effect = _as_text(
                    _w['active_name_effect']) if _as_text(
                    _w['active_name_effect']) in NAME_EFFECT_ITEMS else ''
                white_piece_skin = _as_text(_w['active_piece_skin'])
            if _b:
                black_display_name = _as_text(_b['display_name']) or black_user
                black_banner = _as_text(_b['active_banner'])
                black_frame = _as_text(_b['active_frame'])
                black_name_effect = _as_text(
                    _b['active_name_effect']) if _as_text(
                    _b['active_name_effect']) in NAME_EFFECT_ITEMS else ''
                black_piece_skin = _as_text(_b['active_piece_skin'])
            opponent_row = _by_user.get(opponent_name)
            opponent_country = _as_text(opponent_row['country_code']) if opponent_row else ''  # Beta 93 (conf. 5x)
            # Beta 307 (fase 2, so do adversario): sentinela '0' =
            # sem foto confirmado; hash gravado hex16 igual ao
            # ?avatar_hash= cru do cliente = inalterada omitida
            # (lixo gravado nunca omite — o parametro aqui nao tem
            # a validacao hex do mapa das listas sociais). Qualquer
            # outro caso le o blob so dele e hasheia, SEM escrever:
            # o poll da partida segue somente-leitura (um UPDATE de
            # reparo aqui seguraria lock de escrita durante todo o
            # poll — provado pelo test_beta54, lance concorrente
            # travado). O reparo do hash fica no /auth/me do dono
            # (login/abertura, Beta 307) e nas listas (Betas
            # 305/306), que rodam fora do poll.
            _opp_stored_hash = _as_text(opponent_row['avatar_hash']) \
                if opponent_row and 'avatar_hash' in opponent_row.keys() else ''
            _opp_known_hash = request.args.get('avatar_hash') or ''
            if opponent_row and _opp_stored_hash == '0':
                _opp_avatar_done = True
                _opp_avatar_hash_final = ''
                opponent_avatar = ''
            elif opponent_row and re.fullmatch(r'[0-9a-f]{16}', _opp_stored_hash or '') \
                    and _opp_known_hash == _opp_stored_hash:
                _opp_avatar_done = True
                _opp_avatar_hash_final = _opp_stored_hash
                opponent_avatar = ''
            elif opponent_row:
                _opp_blob = conn.execute(
                    "SELECT avatar FROM users WHERE id = ?",
                    (opponent_row['id'],)).fetchone()
                opponent_avatar = _as_text(_opp_blob['avatar']) if _opp_blob else ''  # Beta 93 (conf. 5x)
                _opp_avatar_hash_final = hashlib.sha256(
                    opponent_avatar.encode('utf-8', 'replace')).hexdigest()[:GAME_AVATAR_HASH_PREFIX_CHARS] \
                    if opponent_avatar else ''
                _opp_avatar_done = True
                # Beta 307: sem UPDATE aqui de proposito (poll
                # somente-leitura, ver comentario da fase 2 acima).
            opponent_display_name = (black_display_name if current_user == white_user
                                     else white_display_name)
            opponent_banner = black_banner if current_user == white_user else white_banner
            opponent_frame = black_frame if current_user == white_user else white_frame
        else:
            # Contra bot: o lado humano tambem mostra nome/capa atuais.
            _human = black_user if white_user.startswith('Bot:') else white_user
            # Beta 327 (latencia): a leitura do humano ja traz
            # rating/calib2_games nesta mesma SELECT (era o
            # player_identities de 1 consulta + o SELECT de rating do
            # describe_ratings). O mapa segue com a ultima linha por
            # nome, igual ao player_identities; o reuso no
            # describe_ratings so vale com 0/1 linha e humano == ator
            # (senao, legado).
            _h_rows = conn.execute(
                "SELECT username, display_name, active_banner, active_frame, active_name_effect, rating, calib2_games "
                "FROM users WHERE CAST(username AS TEXT) = ?",
                (_human,)).fetchall() if _human else []
            _h_ids = {_human: {'display_name': _human, 'active_banner': '', 'active_frame': '', 'active_name_effect': ''}} if _human else {}
            for _r in _h_rows:
                _hn = _as_text(_r['username'])
                if _hn in _h_ids:
                    _h_ids[_hn] = {
                        'display_name': _as_text(_r['display_name']) or _hn,
                        'active_banner': _as_text(_r['active_banner']),
                        'active_frame': _as_text(_r['active_frame']),
                        'active_name_effect': _as_text(
                            _r['active_name_effect']) if _as_text(
                            _r['active_name_effect'])
                        in NAME_EFFECT_ITEMS else '',
                    }
            if _human == current_user and len(_h_rows) <= 1:
                _pre_user = _h_rows[0] if _h_rows else None
            if classic_mode and _human == current_user:
                _prof_rows = conn.execute(
                    "SELECT username, rating, calib2_games FROM classic_profiles "
                    "WHERE CAST(username AS TEXT) = ? AND CAST(mode AS TEXT) = ?",
                    (_human, classic_mode)).fetchall()
                if len(_prof_rows) <= 1:
                    _pre_profile = _prof_rows[0] if _prof_rows else None
            if _human == white_user:
                white_display_name = display_name_of(_h_ids, _human)
                white_banner = banner_of(_h_ids, _human)
                white_frame = frame_of(_h_ids, _human)
                white_name_effect = name_effect_of(_h_ids, _human)
            else:
                black_display_name = display_name_of(_h_ids, _human)
                black_banner = banner_of(_h_ids, _human)
                black_frame = frame_of(_h_ids, _human)
                black_name_effect = name_effect_of(_h_ids, _human)
        # Beta 327: so esta 1a chamada reusa as linhas ja lidas no poll
        # (antes de qualquer escrita); as pos-liquidacao abaixo e no
        # fim do poll seguem sem os parametros, releendo o rating novo.
        display_ratings = describe_ratings(
            conn, game_type, classic_mode, bot_number, bot_rating, white_user, black_user, current_user,
            pre_user=_pre_user, pre_opp_user=_pre_opp_user,
            pre_profile=_pre_profile, pre_opp_profile=_pre_opp_profile,
            online_mode=online_class_mode(time_initial, time_increment) if game_type == 'pvp' and not classic_mode else '',
            rated=bool(rated), game_id=game_id,
            classic_bot_number=classic_bot_number,
            rating_blocked=_rating_blocked, pair_factor=_pair_factor,
        )
        if status == 'active':  # Beta 118/121: futuro/lixo nao congela
            _repaired = _repair_future_last_move(conn, gid, raw_last_move_time)
            if _repaired is not None:
                raw_last_move_time = _repaired
                last_move_time = _repaired
        # Beta 121 (#42): encerrada com liquidação incompleta retenta aqui.
        if status in FINISHED_STATUSES and _retry_incomplete_settlement(
                conn, game_id, game_type, white_user, black_user, winner,
                rated, classic_mode, classic_bot_number, bot_rating):
            display_ratings = describe_ratings(
                conn, game_type, classic_mode, bot_number, bot_rating,
                white_user, black_user, current_user,
                online_mode=online_class_mode(time_initial, time_increment) if game_type == 'pvp' and not classic_mode else '',
            rated=bool(rated), game_id=game_id,
            classic_bot_number=classic_bot_number,
            rating_blocked=_rating_blocked, pair_factor=_pair_factor)
        if auto_abort_idle_game(conn, game_id, history, turn, raw_last_move_time, status, fen, clock_row=row):  # Beta 315: linha ja lida no topo do poll
            status = 'aborted'
            winner = 'aborted'
            _abort_limit = _first_move_limit_seconds(game_type, rated, classic_mode, time_initial) or FIRST_MOVE_LIMIT_SECONDS
            termination_reason = f'Partida abortada automaticamente: primeiro lance não feito em {int(_abort_limit)} segundos.'


        # Beta 103 (MELHORIAS_300 #7): FEN terminal com status 'active' (ex.:
        # escrita interrompida depois do lance final, ou posição gravada por
        # caminho antigo) nunca liquidava no poll — sem relógio, a partida
        # ficava ativa para sempre numa posição acabada. Liquida aqui com a
        # mesma guarda dos demais fins, uma única vez.
        # Ciclo 16 (latencia): o poll reconstruia o tabuleiro 3x
        # (auto-abort, terminal, relogio/claimable). Auto-abort so
        # constroi com candidato; aqui, o tabuleiro terminal de
        # origem ESTRITA fica guardado com a foto de FEN+UCIs p/
        # reuso na secao de relogio/claimable se nada mudou no
        # meio (resgate do bot/releitura fresh trocam FEN/historico
        # e o reuso cai p/ o caminho atual). Fallback divergente
        # (counters/fen) NUNCA reusa: draw_claimable de linha
        # legada segue exatamente como antes.
        _poll_board = None
        _poll_board_fen = None
        _poll_board_ucis = None
        if status == 'active':
            _terminal_board, _terminal_origin = _safe_board_origin(
                fen, history)
            if _terminal_origin == 'strict':
                _poll_board = _terminal_board
                _poll_board_fen = fen
                _poll_board_ucis = tuple(
                    item.get('uci') if isinstance(item, dict) else None
                    for item in history)
            if (_terminal_board is not None and _terminal_board.is_game_over()
                    and not _recorded_bot_flag(
                        game_type, white_user, black_user,
                        white_time, black_time, time_initial)):
                _t_over, _t_status, _t_winner, _t_reason = check_fide_end_conditions(_terminal_board)
                if _t_over:
                    _claimed_t = conn.execute(
                        "UPDATE games SET status = ?, winner = ?, termination_reason = ?, "
                        "draw_offered_by = NULL, takeback_requested_by = NULL, updated_at = CURRENT_TIMESTAMP "
                        "WHERE CAST(id AS TEXT) = ? AND CAST(status AS TEXT) = 'active' AND COALESCE(last_move_time, -1) = COALESCE(?, -1)",
                        (_t_status, _t_winner, _t_reason, game_id, raw_last_move_time))
                    if _claimed_t.rowcount >= 1:
                        status, winner, termination_reason = _t_status, _t_winner, _t_reason
                        draw_offered_by = None
                        takeback_requested_by = None
                        if game_type == 'pvp':
                            update_pvp_game_ratings(conn, white_user, black_user, winner, game_id=game_id)
                            award_pvp_coins(conn, game_id, white_user, black_user, winner, time_initial, time_increment, current_user)
                        # Beta 155 (300#44): sem calibracao 1, o fim contra bot nao
                        # mexe no rating online (era sempre (0, None) atras da flag).
                        rating_change, new_user_rating = 0, None
                        missions_completed = update_bot_missions_for_result(
                            conn, game_type, white_user, black_user, bot_rating,
                            time_initial, time_increment, winner, _t_status, history, game_id=game_id)
                        classic_rating_change = update_classic_rating_result(
                            conn, game_type, classic_mode, classic_bot_number,
                            bot_rating or 0, white_user, black_user, winner, game_id=game_id)
                        if game_type == 'bot' and winner:
                            _t_bot_white = str(white_user).startswith('Bot:')
                            _t_player = black_user if _t_bot_white else white_user
                            award_bot_coins(conn, game_id, _t_player, winner,
                                            not _t_bot_white, time_initial, time_increment)
                            _t_player_won = ((winner == 'white' and not _t_bot_white)
                                             or (winner == 'black' and _t_bot_white))
                            if _t_player_won and bot_seal and not _current_game_is_restored(conn, game_id):
                                award_bot_seal_if_earned(conn, _t_player, bot_seal)
                    else:
                        fresh = conn.execute(f"SELECT {_GAME_ROW_COLUMNS} FROM games WHERE CAST(id AS TEXT) = ?", (game_id,)).fetchone()
                        if fresh:
                            fen = _as_text(fresh['fen'])
                            history = _normalize_history(fresh['history'])
                            turn = _effective_turn(fresh) or _as_text(fresh['turn'])  # Beta 121: vez do FEN
                            status = _as_text(fresh['status'])
                            winner = _as_text(fresh['winner']) or None
                            termination_reason = _as_text(fresh['termination_reason']) or None
                            raw_last_move_time = fresh['last_move_time']
                            last_move_time = _epoch_seconds(raw_last_move_time, 0) or None
        # Resgate do bot: se a vez é do bot e ele está parado há mais de
        # 7 segundos (requisição perdida, motor ocupado ou servidor que
        # reiniciou no meio), ele joga agora nesta consulta de estado.
        # Sem isso o relógio do bot caía até zerar sem ele mover.
        bot_turn = (turn == 'w' and str(white_user).startswith('Bot:')) or \
            (turn == 'b' and str(black_user).startswith('Bot:'))
        # Beta 77: com relógio baixo o resgate espera só 2 s (7 s podia
        # custar a bandeira); se o /move original ainda pensa (lease),
        # o resgate não duplica a chamada ao motor.
        rescue_bot_clock = float(white_time) if turn == 'w' else float(black_time)
        rescue_after = (GAME_BOT_RESCUE_LOW_CLOCK_SECONDS
                        if time_initial > 0 and rescue_bot_clock <= GAME_BOT_RESCUE_LOW_CLOCK_THRESHOLD_SECONDS
                        else GAME_BOT_RESCUE_IDLE_SECONDS)
        if time_initial > 0 and 0 < rescue_bot_clock <= GAME_BOT_RESCUE_LOW_CLOCK_SECONDS:
            # Beta 346: relogio do bot abaixo da espera normal do
            # resgate -- resgata antes de o mostrador zerar (metade
            # do restante, piso de 0,3 s p/ nao duplicar pensamento).
            rescue_after = min(rescue_after, max(0.3, rescue_bot_clock / 2.0))
        if (status == 'active' and game_type == 'bot' and bot_turn
                and last_move_time and time.time() - float(last_move_time) > rescue_after
                and not _bot_thinking_active(game_id)
                and _bot_rescue_allowed(game_id)):
            # Beta 44: o resgate só precisa da posição atual (lance legal + SAN);
            # reconstruir o histórico inteiro a cada resgate pesava e podia
            # derrubar a consulta com erro se o histórico divergisse do FEN.
            try:
                board = chess.Board(fen)
            except (ValueError, TypeError, AssertionError):
                board = None
            if board is not None and not board.is_game_over():
                bot_clock = float(white_time) if turn == 'w' else float(black_time)
                # Beta 295 (print do Gabriel: saiu do app, o tempo
                # dele parou e o bot perdeu no tempo 00:46 x 00:00):
                # a Beta 294 descontava a espera INTEIRA do resgate,
                # entao a ausencia do jogador (app fechado, tela
                # bloqueada, requisicao perdida) caia no relogio do
                # bot. O bot so paga o tempo que PENSOU (think_ms do
                # resgate, abaixo); quem sai na propria vez perde o
                # tempo real pelo last_move_time do servidor. So
                # bandeira aqui se o relogio ja estava zerado.
                rescue_elapsed = max(0.0, time.time() - float(last_move_time))
                rescue_discount = 0.0
                if time_initial > 0 and bot_clock_expired(bot_clock):  # Beta 346: sem graca p/ bot
                    flag_winner, flag_reason = check_timeout_fide(
                        board, 'white' if turn == 'w' else 'black')
                    flag_column = 'white_time' if turn == 'w' else 'black_time'
                    claimed_flag = conn.execute(
                        f"UPDATE games SET status = 'timeout', winner = ?, termination_reason = ?, "
                        f"{flag_column} = 0, draw_offered_by = NULL, takeback_requested_by = NULL, updated_at = CURRENT_TIMESTAMP "  # Beta 103 (300#8)
                        "WHERE CAST(id AS TEXT) = ? AND CAST(status AS TEXT) = 'active' AND COALESCE(last_move_time, -1) = COALESCE(?, -1)",
                        (flag_winner, flag_reason, game_id, raw_last_move_time))
                    if claimed_flag.rowcount >= 1:
                        status, winner, termination_reason = 'timeout', flag_winner, flag_reason
                        if turn == 'w':
                            white_time = 0.0
                        else:
                            black_time = 0.0
                        flag_bot_is_white = str(white_user).startswith('Bot:')
                        flag_player = black_user if flag_bot_is_white else white_user
                        flag_player_white = not flag_bot_is_white
                        award_bot_coins(conn, game_id, flag_player, flag_winner,
                                        flag_player_white, time_initial, time_increment)
                        flag_player_won = (
                            (flag_winner == 'white' and flag_player_white)
                            or (flag_winner == 'black' and not flag_player_white))
                        if flag_player_won and bot_seal and not _current_game_is_restored(conn, game_id):
                            award_bot_seal_if_earned(conn, flag_player, bot_seal)
                        # Beta 155 (300#44): sem calibracao 1, o fim contra bot nao
                        # mexe no rating online (era sempre (0, None) atras da flag).
                        rating_change, new_user_rating = 0, None
                        missions_completed = update_bot_missions_for_result(
                            conn, game_type, white_user, black_user, bot_rating,
                            time_initial, time_increment, flag_winner, 'timeout', history, game_id=game_id)
                        classic_rating_change = update_classic_rating_result(
                            conn, game_type, classic_mode, classic_bot_number,
                            bot_rating or 0, white_user, black_user, flag_winner, game_id=game_id)
                    else:
                        fresh = conn.execute(f"SELECT {_GAME_ROW_COLUMNS} FROM games WHERE CAST(id AS TEXT) = ?", (game_id,)).fetchone()
                        if fresh:
                            fen = _as_text(fresh['fen'])  # Beta 100
                            history = _normalize_history(fresh['history'])
                            turn = _effective_turn(fresh) or _as_text(fresh['turn'])  # Beta 121: vez do FEN  # Beta 100: BLOB não vai ao histórico/payload
                            white_time = _capped_clock(fresh['white_time'], 0)  # Beta 121
                            black_time = _capped_clock(fresh['black_time'], 0)  # Beta 121
                            raw_last_move_time = fresh['last_move_time']
                            last_move_time = _epoch_seconds(raw_last_move_time, 0) or None
                            status = _as_text(fresh['status'])  # Beta 102
                            winner = _as_text(fresh['winner']) or None  # Beta 103 (300#4)
                            termination_reason = _as_text(fresh['termination_reason']) or None  # Beta 103 (300#4)
                    bot_uci = None
                else:
                    bot_uci = None
                    _rescue_think_start = time.time()  # Beta 346: parede real do resgate
                    _lease_token = _claim_bot_thinking(game_id)  # Beta 117
                    if _lease_token:
                        try:
                            # Beta 72/77: motor ocupado, falhando ou com
                            # lance inválido adia o resgate para o próximo
                            # poll, sem lance aleatório e sem 500. Sem
                            # relógio, o bot pensa normal.
                            bot_uci, _think = _validated_bot_result(board, _bot_move_strict(
                                board, bot_rating,
                                remaining_time=bot_clock if time_initial > 0 else None,
                                lease_game_id=game_id, lease_token=_lease_token))
                        except RuntimeError as _exc:
                            # Beta 290: resgate de bot fraco sem motor
                            # joga lance legal; UCI invalido adia.
                            # Beta 298: motor ocupado/falhando nao trava
                            # a partida para sempre. Primeira falha adia
                            # (backoff curto); da segunda em diante, ou
                            # parado ha 20 s+, entra o fallback legal
                            # heuristico -- inclusive bot forte (Mendes
                            # parado era o relato). UCI invalido do
                            # motor tambem cai aqui apos repetir.
                            if list(board.legal_moves) and (
                                    bot_rating < 1320 and _engine_unavailable(_exc)
                                    or _bot_rescue_attempts(game_id) >= 1
                                    or rescue_elapsed >= 20.0):
                                bot_uci = _fallback_bot_move(board)
                                _think = 0
                            else:
                                bot_uci = None
                        finally:
                            _release_bot_thinking(game_id, _lease_token)
                        # Beta 145 (500#171): falha do motor agenda
                        # backoff; sem isso cada poll chamava de novo.
                        if not bot_uci:
                            _bot_rescue_failed(
                                game_id,
                                low_clock=(time_initial > 0 and bot_clock <= GAME_BOT_RESCUE_LOW_CLOCK_THRESHOLD_SECONDS))
                # Beta 346: desconto do resgate = parede real do
                # calculo (fila/fallback incluidos, think medido),
                # nao min(decorrido, think) que apagava a divida.
                # Estourou pensando (inclusive dando mate) = timeout,
                # sem aplicar o lance nem somar incremento.
                _rescue_discount = 0.0
                if bot_uci and time_initial > 0:
                    _rescue_discount = _bot_clock_elapsed(
                        _rescue_think_start, _think)
                    if bot_clock_expired(bot_clock - _rescue_discount):
                        _flag_player = (black_user if str(white_user).startswith('Bot:')
                                        else white_user)
                        _settled_rescue = _settle_flag_timeout(
                            conn, board=board,
                            flagged_color='white' if turn == 'w' else 'black',
                            game_id=game_id,
                            guard_last_move_time=raw_last_move_time,
                            game_type=game_type, white_user=white_user,
                            black_user=black_user, time_initial=time_initial,
                            time_increment=time_increment, history=history,
                            bot_rating=bot_rating,
                            classic_bot_rating=bot_rating or 0,
                            classic_mode=classic_mode,
                            classic_bot_number=classic_bot_number,
                            bot_seal=bot_seal, actor=_flag_player,
                            bot_coin_user=_flag_player,
                            bot_coin_is_white=not str(white_user).startswith('Bot:'),
                            seal_user=_flag_player,
                            seal_winner_colors=(('black',) if str(white_user).startswith('Bot:')
                                                else ('white',)),
                            clear_offers=True, touch_updated_at=True)
                        if _settled_rescue['claimed']:
                            status = 'timeout'
                            winner = _settled_rescue['winner']
                            termination_reason = _settled_rescue['reason']
                            rating_change = _settled_rescue['rating_change']
                            new_user_rating = _settled_rescue['new_user_rating']
                            missions_completed = _settled_rescue['missions_completed']
                            classic_rating_change = _settled_rescue['classic_rating_change']
                            if turn == 'w':
                                white_time = 0.0
                            else:
                                black_time = 0.0
                        bot_uci = None
                if bot_uci:
                    bot_obj = chess.Move.from_uci(bot_uci)
                    if board.is_legal(bot_obj):
                        _bot_rescue_succeeded(game_id)
                        # Foto do estado antes do lance, para a guarda do UPDATE (Beta 44).
                        history_before_turn = raw_turn_text  # Beta 117: 'x' corrompido casa a guarda
                        # Beta 78: a guarda comparava o JSON bruto gravado com
                        # json.dumps do histórico normalizado — linha legada
                        # (chaves reordenadas/espaços/campo extra) nunca casava
                        # e o bot nunca era resgatado. Agora a guarda é por
                        # turno + last_move_time, como nos demais fins (Beta 57):
                        # o primeiro resgate grava um last_move_time novo e o
                        # segundo poll não casa mais.
                        history_before_move_time = raw_last_move_time  # guarda com o valor cru (BLOB casa)
                        history.append({"uci": bot_uci, "san": board.san(bot_obj), "turn": turn})
                        board.push(bot_obj)
                        fen = board.fen()
                        turn = 'w' if board.turn == chess.WHITE else 'b'
                        # Beta 346: desconto = parede real do resgate
                        # (acima); ausencia anterior nao entra (295),
                        # divida nao e apagada e incremento so sem
                        # estourar (a bandeira ja liquidou acima).
                        _discount = _rescue_discount
                        if history[-1]['turn'] == 'w':
                            white_time = float(white_time) - _discount + float(time_increment or 0)
                        else:
                            black_time = float(black_time) - _discount + float(time_increment or 0)
                        history[-1].update({"white_time": round(float(white_time), GAME_HISTORY_CLOCK_DECIMALS),
                                            "black_time": round(float(black_time), GAME_HISTORY_CLOCK_DECIMALS)})
                        last_move_time = time.time()
                        # Beta 53: se o lance de resgate encerra a partida
                        # (mate, afogamento, repetição...), o UPDATE abaixo
                        # grava também o fim e a liquidação roda aqui. Antes,
                        # só FEN/histórico eram gravados e a partida ficava
                        # 'active' numa posição terminal, sem liquidar nada
                        # (reproduzido com mate de resgate em test_beta53).
                        rescue_over, rescue_status, rescue_winner, rescue_reason = check_fide_end_conditions(board)
                        # Beta 44: guarda de turno+histórico no UPDATE. Dois polls
                        # concorrentes podiam calcular o resgate ao mesmo tempo e
                        # o segundo sobrescrevia o lance do primeiro (lost update).
                        # Se a guarda falha, outro poll já moveu: relê a linha e
                        # segue com o estado verdadeiro do banco.
                        if rescue_over:
                            applied = conn.execute(
                                "UPDATE games SET fen = ?, history = ?, turn = ?, white_time = ?, "
                                "black_time = ?, last_move_time = ?, status = ?, winner = ?, "
                                "termination_reason = ?, draw_offered_by = NULL, takeback_requested_by = NULL, updated_at = CURRENT_TIMESTAMP "  # Beta 103 (300#8)
                                "WHERE CAST(id AS TEXT) = ? AND CAST(status AS TEXT) = 'active' AND CAST(turn AS TEXT) = ? AND COALESCE(last_move_time, -1) = COALESCE(?, -1)",
                                (fen, json.dumps(history), turn, white_time, black_time,
                                 last_move_time, rescue_status, rescue_winner, rescue_reason,
                                 game_id, history_before_turn, history_before_move_time))
                        else:
                            applied = conn.execute(
                                "UPDATE games SET fen = ?, history = ?, turn = ?, white_time = ?, "
                                "black_time = ?, last_move_time = ?, updated_at = CURRENT_TIMESTAMP "
                                "WHERE CAST(id AS TEXT) = ? AND CAST(status AS TEXT) = 'active' AND CAST(turn AS TEXT) = ? AND COALESCE(last_move_time, -1) = COALESCE(?, -1)",
                                (fen, json.dumps(history), turn, white_time, black_time,
                                 last_move_time, game_id, history_before_turn,
                                 history_before_move_time))
                        if applied.rowcount >= 1 and rescue_over:
                            # Liquidação do fim pelo resgate, espelhando o
                            # encerramento do /move: moedas, selo, rating,
                            # missões e Bermuda uma única vez (guardas próprias).
                            status, winner, termination_reason = rescue_status, rescue_winner, rescue_reason
                            rescue_bot_is_white = str(white_user).startswith('Bot:')
                            rescue_player = black_user if rescue_bot_is_white else white_user
                            rescue_player_white = not rescue_bot_is_white
                            award_bot_coins(conn, game_id, rescue_player, rescue_winner,
                                            rescue_player_white, time_initial, time_increment)
                            rescue_player_won = (
                                (rescue_winner == 'white' and rescue_player_white)
                                or (rescue_winner == 'black' and not rescue_player_white))
                            if rescue_player_won and bot_seal and not _current_game_is_restored(conn, game_id):
                                award_bot_seal_if_earned(conn, rescue_player, bot_seal)
                            # Beta 155 (300#44): sem calibracao 1, o fim contra bot nao
                            # mexe no rating online (era sempre (0, None) atras da flag).
                            rating_change, new_user_rating = 0, None
                            missions_completed = update_bot_missions_for_result(
                                conn, game_type, white_user, black_user, bot_rating,
                                time_initial, time_increment, rescue_winner, rescue_status, history, game_id=game_id)
                            classic_rating_change = update_classic_rating_result(
                                conn, game_type, classic_mode, classic_bot_number,
                                bot_rating or 0, white_user, black_user, rescue_winner, game_id=game_id)
                        if applied.rowcount < 1:
                            fresh = conn.execute(f"SELECT {_GAME_ROW_COLUMNS} FROM games WHERE CAST(id AS TEXT) = ?", (game_id,)).fetchone()
                            if fresh:
                                fen = _as_text(fresh['fen'])  # Beta 100
                                history = _normalize_history(fresh['history'])
                                turn = _effective_turn(fresh) or _as_text(fresh['turn'])  # Beta 121: vez do FEN  # Beta 100: BLOB não vai ao histórico/payload
                                white_time = _capped_clock(fresh['white_time'], 0)  # Beta 121  # Beta 72
                                black_time = _capped_clock(fresh['black_time'], 0)  # Beta 121  # Beta 72
                                raw_last_move_time = fresh['last_move_time']
                                last_move_time = _epoch_seconds(raw_last_move_time, 0) or None
                                status = _as_text(fresh['status'])  # Beta 102

        now = time.time()
        w_time = float(white_time)
        b_time = float(black_time)
        # Tabuleiro reconstruído no máximo uma vez por consulta: o polling online
        # chama /state a cada 800 ms e reconstruir o histórico duas vezes pesava.
        # Ciclo 16: reusa o estrito da checagem terminal somente se
        # FEN + sequencia de UCIs seguem identicos aos da foto
        # (resgate do bot aplicado, releitura fresh de terminal/
        # resgate/timeout ou qualquer troca invalida e o caminho
        # atual reconstrói). Sem relogio, o claimable abaixo reusa
        # o mesmo state_board em vez de reconstruir a 3a vez.
        state_board = _poll_board if (
            _poll_board is not None and fen == _poll_board_fen
            and tuple(item.get('uci') if isinstance(item, dict)
                      else None for item in history)
            == _poll_board_ucis) else None

        _state_bot_flag = (_recorded_bot_flag(
            game_type, white_user, black_user,
            white_time, black_time, time_initial)
            if status == 'active' else None)
        if status == 'active' and time_initial > 0 and (last_move_time or _state_bot_flag):
            elapsed = max(0.0, now - _epoch_seconds(last_move_time, now))  # Beta 80; BLOB decodificado
            # Beta 44: se o histórico gravado divergir do FEN, a reconstrução
            # levantava ValueError e derrubava toda a consulta (500 a cada poll).
            # Cai para o tabuleiro do FEN; o caminho de empate reivindicável
            # continua tentando o histórico com a própria proteção.
            if state_board is None:
                try:
                    state_board = board_from_game_state(fen, history)
                except ValueError:
                    state_board = None
            # Beta 72: FEN corrompido não derruba o poll; sem tabuleiro,
            # só os relógios são exibidos (sem liquidar timeout).
            if state_board is not None:
                board = state_board
            else:
                try:
                    board = chess.Board(fen)
                except (ValueError, TypeError, AssertionError):
                    board = None
            # Beta 162 (300#39): um caminho só para brancas/pretas via
            # _settle_flag_timeout (espectador também liquida, Beta 80;
            # moedas/selo do bot vão para o jogador, não para o poll).
            if turn in ('w', 'b') or _state_bot_flag:
                _flagged_color = _state_bot_flag or (
                    'white' if turn == 'w' else 'black')
                # Beta 295: na vez do bot, a ausencia do jogador nao
                # desconta nem derruba a bandeira do bot (o resgate
                # cobra so o pensamento). Na vez do jogador, o
                # tempo real fora do app conta inteiro.
                _bot_to_move = game_type == 'bot' and (
                    (turn == 'w' and str(white_user).startswith('Bot:'))
                    or (turn == 'b' and str(black_user).startswith('Bot:')))
                if _state_bot_flag:
                    # Beta 346 (juiz): bandeira gravada do bot liquida
                    # independente da vez (antes do relogio do jogador
                    # e de qualquer mate posterior).
                    _flagged = True
                    if _state_bot_flag == 'white':
                        w_time = 0.0
                    else:
                        b_time = 0.0
                elif _bot_to_move:
                    # Beta 346: relogio gravado do bot <= 0 liquida no
                    # poll (sem graca, sem lance extra a 0:00); a
                    # ausencia segue nao contando (Beta 295).
                    _flagged = bot_clock_expired(
                        white_time if turn == 'w' else black_time)
                    # Beta 298: mostrador do bot desconta o decorrido
                    # (teto de 12 s). Beta 346: piso de exibicao --
                    # nunca 0:00 active na vez do bot.
                    _shown = min(elapsed, 12.0)
                    _floor = BOT_CLOCK_DISPLAY_FLOOR_SECONDS
                    if turn == 'w':
                        w_time = max(_floor if white_time > 0 else 0.0,
                                     white_time - _shown)
                    else:
                        b_time = max(_floor if black_time > 0 else 0.0,
                                     black_time - _shown)
                elif turn == 'w':
                    w_time = max(0.0, white_time - elapsed)
                    _flagged = clock_expired(white_time - elapsed)
                else:
                    b_time = max(0.0, black_time - elapsed)
                    _flagged = clock_expired(black_time - elapsed)
                if _flagged and board is not None:
                    _bot_is_white = str(white_user).startswith('Bot:')
                    _player_user = black_user if _bot_is_white else white_user
                    _settled = _settle_flag_timeout(
                        conn, board=board,
                        flagged_color=_flagged_color,
                        game_id=game_id,
                        guard_last_move_time=raw_last_move_time,
                        game_type=game_type, white_user=white_user,
                        black_user=black_user, time_initial=time_initial,
                        time_increment=time_increment, history=history,
                        bot_rating=bot_rating,
                        classic_bot_rating=bot_rating or 0,
                        classic_mode=classic_mode,
                        classic_bot_number=classic_bot_number,
                        bot_seal=bot_seal, actor=current_user,
                        bot_coin_user=_player_user,
                        bot_coin_is_white=not _bot_is_white,
                        seal_user=_player_user,
                        seal_winner_colors=('black',) if _bot_is_white else ('white',),
                        clear_offers=True, touch_updated_at=True)
                    winner = _settled['winner']
                    termination_reason = _settled['reason']
                    status = 'timeout'
                    if not _settled['claimed']:
                        # Beta 54: lance aplicado depois da leitura — o
                        # UPDATE não casou, nada liquidou e a resposta
                        # relê o estado verdadeiro.
                        fresh = conn.execute(f"SELECT {_GAME_ROW_COLUMNS} FROM games WHERE CAST(id AS TEXT) = ?", (game_id,)).fetchone()
                        if fresh:
                            status = _as_text(fresh['status'])  # Beta 102
                            winner = _as_text(fresh['winner']) or None  # Beta 103 (300#4)
                            termination_reason = _as_text(fresh['termination_reason']) or None  # Beta 103 (300#4)
                            fen = _as_text(fresh['fen'])  # Beta 100
                            history = _normalize_history(fresh['history'])
                            turn = _effective_turn(fresh) or _as_text(fresh['turn'])  # Beta 121: vez do FEN
                            white_time = _capped_clock(fresh['white_time'], 0)  # Beta 121
                            black_time = _capped_clock(fresh['black_time'], 0)  # Beta 121
                            raw_last_move_time = fresh['last_move_time']
                            last_move_time = _epoch_seconds(raw_last_move_time, 0) or None
                            w_time = float(white_time)
                            b_time = float(black_time)
                    else:
                        rating_change = _settled['rating_change']
                        new_user_rating = _settled['new_user_rating']
                        missions_completed = _settled['missions_completed']
                        classic_rating_change = _settled['classic_rating_change']

        # Beta 103 (MELHORIAS_300 #6): display_ratings foi calculado ANTES do
        # resgate/timeout/terminal deste poll — a resposta que encerra a
        # partida mostrava o rating velho (400) com o banco já em 300.
        # (Dentro do `with get_db()`; fora dele a conexão já fechou.)
        if initial_status == 'active' and status != 'active':
            display_ratings = describe_ratings(
                conn, game_type, classic_mode, bot_number, bot_rating, white_user, black_user, current_user,
                online_mode=online_class_mode(time_initial, time_increment) if game_type == 'pvp' and not classic_mode else '',
            rated=bool(rated), game_id=game_id,
            classic_bot_number=classic_bot_number,
            rating_blocked=_rating_blocked, pair_factor=_pair_factor)
            draw_offered_by = None  # Beta 103 (300#8)
            takeback_requested_by = None  # Beta 103 (300#8)
    player_color = 'white' if current_user and white_user == current_user else ('black' if current_user and black_user == current_user else 'spectator')
    if player_color == 'spectator' and status == 'waiting' and current_user and current_user == creator_user \
            and creator_color in ('white', 'black'):
        player_color = creator_color  # Beta 72: criador do desafio waiting
    first_left = first_move_seconds_left(
        history, turn, last_move_time, status, fen, time_initial=time_initial,
        limit_seconds=_first_move_limit_seconds(game_type, rated, classic_mode, time_initial))  # Beta 121/132/138
    claimable = None
    # Tripla repetição exige pelo menos 8 meios-lances; antes disso nem monta o tabuleiro.
    if status == 'active' and len(history) >= GAME_CLAIMABLE_DRAW_MIN_PLIES:
        try:
            claimable = claimable_draw_reason(state_board or board_from_game_state(fen, history))
        except ValueError:
            claimable = None

    # Beta 107 (300#58): o poll de 800 ms devolvia o histórico inteiro a
    # cada consulta (91% do payload numa partida de 80 lances). O cliente
    # manda o tamanho do histórico que já tem (?history_len=N); se nada
    # mudou, o servidor devolve lista vazia + history_unchanged e o
    # cliente mantém o histórico local. Lance novo, volta-lance ou
    # restauração mudam o tamanho e o histórico integral volta.
    _client_history_len = parse_bounded_integer(
        request.args.get('history_len'), 0, GAME_HISTORY_LEN_MAX)
    # Beta 115: tamanho igual não basta — a assinatura precisa bater,
    # senão histórico local divergente do mesmo tamanho nunca corrige.
    _history_sig = _history_signature(history)
    _client_history_sig = request.args.get('history_sig') or ''
    _history_unchanged = (
        _client_history_len is not None
        and _client_history_len == len(history)
        and _client_history_sig == _history_sig)
    # Beta 138 (500#191, parcial): avatar base64 nao precisa voltar
    # a cada poll. O servidor manda o hash; cliente que devolver
    # ?avatar_hash=<hash> recebe opponent_avatar='' +
    # opponent_avatar_unchanged. Cliente atual (sem o parametro)
    # segue recebendo o avatar integral, sem mudanca visual.
    # Beta 307: em partida PvP o hash ja vem resolvido da fase 1/2
    # acima (_opp_avatar_done) — inclusive o caso inalterado, em
    # que opponent_avatar esta '' de proposito e o hash NAO pode
    # ser recalculado do texto vazio. Contra bot (sem foto) o
    # calculo antigo segue valendo (opponent_avatar='' -> '').
    if _opp_avatar_done:
        _avatar_hash = _opp_avatar_hash_final
    else:
        _avatar_hash = hashlib.sha256(
            opponent_avatar.encode('utf-8', 'replace')).hexdigest()[:GAME_AVATAR_HASH_PREFIX_CHARS] \
            if opponent_avatar else ''
    _avatar_unchanged = bool(_avatar_hash) and \
        (request.args.get('avatar_hash') or '') == _avatar_hash
    # Ciclo 2: 1a entrega desta posicao ao participante (entrega
    # verificada p/ o credito de lag; poll repetido nao renova).
    if status == 'active' and current_user in (white_user, black_user):
        _record_state_served(gid, current_user, len(history))
    return jsonify({
        "game_id": gid,
        "server_time": time.time(),  # Ciclo 1: guarda anti-estado-velho do JS
        "white_user": white_user or 'Aguardando...',
        "black_user": black_user or 'Aguardando...',
        # Beta 294: exibicao sempre com nome atual + capa dos dois
        # lados (white/black_user seguem username p/ comparacoes).
        "white_display_name": white_display_name or white_user or 'Aguardando...',
        "black_display_name": black_display_name or black_user or 'Aguardando...',
        "white_banner": white_banner,
        "black_banner": black_banner,
        "white_frame": white_frame,
        "black_frame": black_frame,
        "white_name_effect": white_name_effect,  # Beta 358
        "black_name_effect": black_name_effect,
        "white_piece_skin": white_piece_skin,
        "black_piece_skin": black_piece_skin,
        "opponent_display_name": opponent_display_name,
        "opponent_banner": opponent_banner,
        "opponent_frame": opponent_frame,
        "player_color": player_color,
        # Beta 132 (500#179): criador aguardando cor aleatoria nao e espectador.
        "waiting_creator": bool(status == 'waiting' and current_user and current_user == creator_user),
        "game_type": game_type,
        "time_initial": time_initial,
        "time_increment": time_increment,
        # Beta 116: relógio gravado negativo não vai ao payload.
        "white_time": _bot_display_clock(
            w_time, str(white_user).startswith('Bot:')),
        "black_time": _bot_display_clock(
            b_time, str(black_user).startswith('Bot:')),
        "fen": fen,
        "history": [] if _history_unchanged else history,
        "history_len": len(history),
        "history_sig": _history_sig,  # Beta 115: cliente confere a dele
        "history_unchanged": _history_unchanged,
        "turn": turn,
        "status": status,
        "winner": winner,
        "termination_reason": termination_reason,
        "bot_number": bot_number,
        "bot_rating": bot_rating,
        "bot_strength_level": get_bot_strength_profile(bot_rating)['level'] if game_type == 'bot' else None,
        "bot_seal": bot_seal,
        "opponent_country": opponent_country,
        "opponent_avatar": '' if _avatar_unchanged else opponent_avatar,
        "opponent_avatar_hash": _avatar_hash,
        "opponent_avatar_unchanged": _avatar_unchanged,
        "rated": bool(rated),
        "classic_mode": classic_mode or "",
        "bot_pending": bool(status == 'active' and game_type == 'bot' and (
            (turn == 'w' and str(white_user).startswith('Bot:'))
            or (turn == 'b' and str(black_user).startswith('Bot:')))),  # Beta 346
        "draw_offered_by": draw_offered_by if status == 'active' else None,  # Beta 103 (300#8)
        "draw_claimable": bool(claimable),
        "draw_claim_reason": claimable[1] if claimable else None,
        "takeback_requested_by": takeback_requested_by if status == 'active' else None,  # Beta 103 (300#8)
        "missions_completed": missions_completed,
        "rating_change": rating_change,
        "new_rating": new_user_rating,
        "classic_rating_change": classic_rating_change,
        "display_ratings": display_ratings,
        "first_move_seconds_left": (
            None if first_left is None else round(max(0.0, first_left), GAME_CLOCK_DISPLAY_DECIMALS)
        ),
        # Beta 116: paridade quando o histórico legado não tem 'turn'.
        "player_has_moved": _player_has_moved(
            history, 'w' if player_color == 'white' else 'b', fen
        ) if player_color != 'spectator' else True  # Beta 121: FEN conta
    })

@game_bp.route('/game/<game_id>/move', methods=['POST'])
@rate_limit(max_requests=GAME_MOVE_RATE_LIMIT, window_seconds=GAME_RATE_WINDOW_SECONDS)
def game_move(game_id):
    """Aplica um lance legal do jogador da vez e devolve o novo estado. Acesso: participante da
    partida (conta ou convidado dono contra bot), na sua vez.
    """
    data = _json_dict(request.get_json(silent=True))  # Beta 95: corpo não-objeto não é 500
    supplied_username = _text_field(data.get('username', '')).strip()
    move_uci = _text_field(data.get('move', '')).strip().lower()

    if not supplied_username and not session.get('username') or not has_uci_format(move_uci):
        return jsonify({"error": "Lance ou jogador inválido."}), 400

    reopened_conn = False
    with get_db() as conn:
        begin_scoped_transaction(conn, f"game:{game_id}")
        username = resolve_game_actor(conn, game_id)  # Beta 135 (500#154)
        if not username:
            return jsonify({"error": "Autenticação necessária para mover com uma conta registrada."}), 401
        row = conn.execute(f"SELECT {_GAME_ROW_COLUMNS} FROM games WHERE CAST(id AS TEXT) = ?", (game_id,)).fetchone()
        if not row:
            return jsonify({"error": "Partida não encontrada."}), 404

        gid = _as_text(row['id'])  # Beta 117: id BLOB nao derruba jsonify
        white_user = _as_text(row['white_user'])  # Beta 102
        black_user = _as_text(row['black_user'])
        game_type = _as_text(row['game_type'])  # Beta 100: textos decodificados na escrita
        # Beta 72: NULL/corrompido em relógios e ratings não vira 500.
        time_initial = _clamp_time_initial(row['time_initial'])
        time_increment = _clamp_time_increment(row['time_increment'])
        white_time = _capped_clock(row['white_time'], 0)  # Beta 121: ativa, texto nao ressuscita
        black_time = _capped_clock(row['black_time'], 0)
        last_move_time = row['last_move_time']
        # Beta 57: foto do last_move_time lido, para os UPDATEs finais
        # guardados conferirem que a partida não mudou (o /state não toma
        # a trava por jogo e pode encerrar entre a leitura e a gravação).
        orig_last_move_time = last_move_time
        fen = _as_text(row['fen'])  # Beta 100
        history = _normalize_history(row['history'])
        turn = _effective_turn(row)  # Beta 100: inválido cai para a vez do FEN (None -> 409 abaixo)
        status = _as_text(row['status'])  # Beta 100
        bot_rating = _safe_int(row['bot_rating'], 0)
        bot_number = _safe_int(row['bot_number'], 0)
        bot_seal = seal_for_game_fields(row['bot_seal'], row['classic_bot_number'], row['classic_mode'])  # Beta 349: idem
        classic_mode = _as_text(row['classic_mode'])  # Beta 100: BLOB perdia a liquidação Bermuda
        classic_bot_number = _safe_int(row['classic_bot_number'], 0)
        rated = _safe_int(row['rated'], 0)  # Beta 89: texto '0' não conta como ranqueada
        # Beta 168 (300#51): colunas garantidas pelo schema/_GAME_ROW_COLUMNS.
        orig_draw_offered_by = _as_text(row['draw_offered_by'])
        orig_takeback_requested_by = _as_text(row['takeback_requested_by'])
        response_draw_offered_by = orig_draw_offered_by
        response_takeback_requested_by = orig_takeback_requested_by
        # Beta 147 (500#105): credito de lag ja usado por cada lado,
        # saneado p/ [0, orcamento] — negativo/texto/NaN gravado nao
        # reabre o teto, gigante nao vira credito futuro. Os UPDATEs
        # do lance gravam o valor absoluto novo (idempotente entre o
        # UPDATE intermediario do bot e o final).
        _lag_budget = lag_compensation_budget(time_initial)

        def _lag_used(column):
            # Beta 168 (300#51): lag_credit_* garantidas pela migracao de
            # core/db.py e selecionadas em _GAME_ROW_COLUMNS.
            _pool_cap = _lag_budget + GAME_LAG_ALLOWANCE_SECONDS
            used = _safe_float(row[column], _pool_cap)
            if used != used or used < 0:
                return _pool_cap  # corrompido: pool esgotado
            return min(_pool_cap, used)

        lag_credit_white = _lag_used('lag_credit_white')
        lag_credit_black = _lag_used('lag_credit_black')

        # Beta 72: participante (ou convidado dono, via resolve_game_actor)
        # é exigido ANTES do atalho de reenvio — antes, qualquer conta que
        # adivinhasse o lance recebia fen/histórico/relógios da partida.
        if username not in (white_user, black_user):
            return jsonify({"error": "Você não é participante desta partida."}), 403

        # Beta 346 (juiz): bandeira antiga gravada do bot vem antes
        # do relogio do jogador e de qualquer mate que ele tente --
        # ela caiu primeiro. Liquida pelo settle (timeout do bot).
        _move_bot_flag = (_recorded_bot_flag(
            game_type, white_user, black_user,
            white_time, black_time, time_initial)
            if status == 'active' else None)
        if _move_bot_flag:
            board = _safe_board(fen, history)
            if board is None:
                return jsonify({"error": "Registro da partida inconsistente; recarregue a página."}), 409
            _settled_old = _settle_flag_timeout(
                conn, board=board, flagged_color=_move_bot_flag,
                game_id=game_id, guard_last_move_time=orig_last_move_time,
                game_type=game_type, white_user=white_user,
                black_user=black_user, time_initial=time_initial,
                time_increment=time_increment, history=history,
                bot_rating=bot_rating, classic_bot_rating=bot_rating or 0,
                classic_mode=classic_mode,
                classic_bot_number=classic_bot_number,
                bot_seal=bot_seal, actor=username,
                bot_coin_user=username,
                bot_coin_is_white=username == white_user,
                # Beta 349: bandeira antiga do bot caida liquida vitoria
                # do jogador e TENTA o selo na hora (igual claim_timeout);
                # antes seal_user=None adiava o titulo p/ outra vitoria.
                seal_user=username,
                seal_winner_colors=tuple(
                    _color for _color, _user in
                    (('white', white_user), ('black', black_user))
                    if _user == username),
                clear_offers=False, touch_updated_at=False)
            _old_winner, _old_reason = (_settled_old['winner'],
                                        _settled_old['reason'])
            if not _settled_old['claimed']:
                fresh = conn.execute("SELECT status, winner, termination_reason FROM games WHERE CAST(id AS TEXT) = ?", (game_id,)).fetchone()
                if fresh:
                    return jsonify(_timeout_move_payload(
                        fen=fen, history=history, turn=turn,
                        white_time=0.0 if _move_bot_flag == 'white' else white_time,
                        black_time=0.0 if _move_bot_flag == 'black' else black_time,
                        white_user=white_user, black_user=black_user,
                        status=_as_text(fresh['status']),
                        winner=_as_text(fresh['winner']),
                        reason=_as_text(fresh['termination_reason'])))
            return jsonify(_timeout_move_payload(
                fen=fen, history=history, turn=turn,
                white_time=0.0 if _move_bot_flag == 'white' else white_time,
                black_time=0.0 if _move_bot_flag == 'black' else black_time,
                white_user=white_user, black_user=black_user,
                status='timeout', winner=_old_winner, reason=_old_reason,
                earned_coins=_settled_old['bot_earned_coins'],
                missions_completed=_settled_old['missions_completed'],
                rating_change=_settled_old['rating_change'],
                new_rating=_settled_old['new_user_rating'],
                classic_rating_change=_settled_old['classic_rating_change']))

        # Beta 77: reenvio idempotente completo. Se o lance já foi
        # gravado e o bot ainda não respondeu (503/motor ocupado), o
        # retry devolve o estado pendente em vez de 403 "não é sua vez".
        # Se o bot já respondeu, devolve o estado atual completo.
        player_turn = 'w' if username == white_user else 'b'
        if game_type == 'bot' and history:
            if (status == 'active' and turn != player_turn
                    and history[-1].get('uci') == move_uci
                    and history[-1].get('turn') == player_turn):
                payload = _move_payload_from_row(row, time_initial)
                payload['bot_pending'] = True
                payload['retry_after_ms'] = GAME_BOT_PENDING_RETRY_AFTER_MS  # Beta 205 (300#100)
                return jsonify(payload)
            if (status == 'active' and len(history) >= 2 and history[-2].get('uci') == move_uci  # Beta 129 (500#183)
                    and history[-2].get('turn') == player_turn
                    and history[-1].get('turn') != player_turn):
                return jsonify(_move_payload_from_row(row, time_initial))

        if status != 'active':
            return jsonify({"error": "Esta partida não está ativa."}), 400
        # Beta 121: game_type desconhecido nao cai no ramo PvP.
        if game_type not in ('pvp', 'bot'):
            return jsonify({"error": "Registro da partida inconsistente; recarregue a página."}), 409

        if turn is None:  # Beta 100: turn e FEN podres — lance no escuro, nunca
            return jsonify({"error": "Registro da partida inconsistente; recarregue a página."}), 409

        # Validação estrita de identidade e turno (Anti-Cheat)
        if turn == 'w' and white_user != username:
            return jsonify({"error": "Não é a sua vez de jogar (Turno das Brancas)."}), 403
        if turn == 'b' and black_user != username:
            return jsonify({"error": "Não é a sua vez de jogar (Turno das Pretas)."}), 403

        now = time.time()
        _repaired = _repair_future_last_move(conn, game_id, last_move_time, now)  # Beta 118
        if _repaired is not None:
            last_move_time = _repaired
            orig_last_move_time = _repaired
        if auto_abort_idle_game(conn, game_id, history, turn, last_move_time, status, fen):  # Beta 121
            return jsonify({
                "error": "Partida abortada automaticamente: primeiro lance não feito em 20 segundos.",
                "game_over": True, "status": "aborted", "winner": "aborted"
            }), 409
        w_time = float(white_time)
        b_time = float(black_time)
        # Beta 52: histórico divergente não derruba mais o lance com 500;
        # usa o tabuleiro do FEN (ver _safe_board).
        board = _safe_board(fen, history)
        if board is None:
            return jsonify({"error": "Registro da partida inconsistente; recarregue a página."}), 409
        # Beta 117: posicao ja terminal (afogamento/mate) com bandeira
        # caida liquida pelo tabuleiro, nao como vitoria por tempo.
        if board.is_game_over():
            settled_terminal = _settle_expired_clock(conn, game_id, row, username)
            if settled_terminal:
                return settled_terminal

        if time_initial > 0 and last_move_time:
            # Beta 147 (500#105): credito limitado ao restante do
            # orcamento do lado que move; o usado novo (absoluto) vai
            # nos UPDATEs guardados do lance abaixo.
            _server_elapsed = max(0.0, now - _epoch_seconds(last_move_time, now))
            _lag_used_now = lag_credit_white if turn == 'w' else lag_credit_black
            _verified = _verified_delivery(
                gid, username, len(history),
                _epoch_seconds(last_move_time, 0) or None,
                time_initial, data.get('anim_delay_ms', 0))
            elapsed = apply_lag_compensation(
                _server_elapsed, data.get('client_elapsed_ms'),
                budget_remaining=(_lag_budget + GAME_LAG_ALLOWANCE_SECONDS
                                  - _lag_used_now),
                is_premove=bool(data.get('is_premove')),
                anim_delay_ms=data.get('anim_delay_ms', 0),
                verified_delivery=_verified)
            # So o credito alem do gratis verificado consome o pool
            # (inclui o excedente de poll atrasado/animacao declarada).
            _unverified = max(0.0, (_server_elapsed - elapsed)
                              - (_verified or 0.0))
            if turn == 'w':
                lag_credit_white = _lag_used_now + _unverified
            else:
                lag_credit_black = _lag_used_now + _unverified
            # Beta 162 (300#39): bandeira do lado da vez num caminho só
            # (sem selo e earned PvP 0, como sempre foi nesta rota).
            if turn == 'w':
                w_time -= elapsed
                _remaining = w_time
            else:
                b_time -= elapsed
                _remaining = b_time
            # Beta 346: premove SEM entrega verificada nao ressuscita
            # relogio zerado na parede do servidor (pool 0,90 + graca
            # 0,5 devolvia ate ~1,4 s apos o zero). Premove honesto
            # com entrega verificada segue sem cobranca, como antes.
            _clock_before = white_time if turn == 'w' else black_time
            _premove_dead = (bool(data.get('is_premove'))
                             and _verified is None
                             and _server_elapsed >= _clock_before)
            if clock_expired(_remaining) or _premove_dead:
                _settled = _settle_flag_timeout(
                    conn, board=board,
                    flagged_color='white' if turn == 'w' else 'black',
                    game_id=game_id,
                    guard_last_move_time=orig_last_move_time,
                    game_type=game_type, white_user=white_user,
                    black_user=black_user, time_initial=time_initial,
                    time_increment=time_increment, history=history,
                    bot_rating=bot_rating,
                    classic_bot_rating=bot_rating or 0,
                    classic_mode=classic_mode,
                    classic_bot_number=classic_bot_number,
                    bot_seal=bot_seal, actor=username,
                    bot_coin_user=username,
                    bot_coin_is_white=username == white_user,
                    seal_user=None, seal_winner_colors=(),
                    clear_offers=False, touch_updated_at=False)
                winner, reason = _settled['winner'], _settled['reason']
                _final_white = 0.0 if turn == 'w' else white_time
                _final_black = 0.0 if turn == 'b' else black_time
                if not _settled['claimed']:
                    fresh = conn.execute("SELECT status, winner, termination_reason FROM games WHERE CAST(id AS TEXT) = ?", (game_id,)).fetchone()
                    if fresh:
                        return jsonify(_timeout_move_payload(
                            fen=fen, history=history, turn=turn,
                            white_time=_final_white, black_time=_final_black,
                            white_user=white_user, black_user=black_user,
                            status=_as_text(fresh['status']),
                            winner=_as_text(fresh['winner']),
                            reason=_as_text(fresh['termination_reason'])))
                    return jsonify(_timeout_move_payload(
                        fen=fen, history=history, turn=turn,
                        white_time=_final_white, black_time=_final_black,
                        white_user=white_user, black_user=black_user,
                        status='timeout', winner=winner, reason=reason))
                return jsonify(_timeout_move_payload(
                    fen=fen, history=history, turn=turn,
                    white_time=_final_white, black_time=_final_black,
                    white_user=white_user, black_user=black_user,
                    status='timeout', winner=winner, reason=reason,
                    earned_coins=_settled['bot_earned_coins'],
                    missions_completed=_settled['missions_completed'],
                    rating_change=_settled['rating_change'],
                    new_rating=_settled['new_user_rating'],
                    classic_rating_change=_settled['classic_rating_change']))
            if turn == 'w':
                w_time = w_time + time_increment  # Beta 129 (500#106): debito da graca preservado
            else:
                b_time = b_time + time_increment  # Beta 129 (500#106)

        try:
            move_obj = chess.Move.from_uci(move_uci)
        except Exception:
            return jsonify({"error": "Formato de lance UCI inválido."}), 400

        if not board.is_legal(move_obj):
            # Ciclo 3 (P6): ilegal nao consome a entrega verificada
            # (peek acima); o retry com o lance certo mantem o credito.
            return jsonify({"error": "Lance ilegal segundo as regras da FIDE."}), 400

        # Lance legal: agora sim consome a entrega desta posicao. Se a
        # gravacao nao casar (corrida), os retornos restauram a entrada.
        _verified_entry = _consume_verified_delivery(
            gid, username, len(history))
        san = board.san(move_obj)
        board.push(move_obj)
        history.append({"uci": move_uci, "san": san, "turn": turn, "white_time": round(w_time, GAME_HISTORY_CLOCK_DECIMALS), "black_time": round(b_time, GAME_HISTORY_CLOCK_DECIMALS)})
        next_turn = 'w' if board.turn == chess.WHITE else 'b'
        last_move_time = time.time()

        is_over, end_status, winner, reason = check_fide_end_conditions(board)

        bot_moved = None
        if not is_over and game_type == 'bot':
            bot_color_name = 'white' if board.turn == chess.WHITE else 'black'
            bot_clock = w_time if board.turn == chess.WHITE else b_time
            # Beta 77: sem relógio o bot pensa os 4 s normais (antes
            # remaining_time=0 caía no modo instantâneo).
            bot_time = bot_clock if time_initial > 0 else None
            bot_flagged = time_initial > 0 and bot_clock_expired(bot_clock)  # Beta 346: bot sem graca de lag
            bot_uci = None
            if not bot_flagged:
                # Beta 76 (bug profundo de fluidez): o bot PENSAVA dentro da
                # transação de escrita — no SQLite segurando o BEGIN
                # IMMEDIATE (todas as outras escritas travavam por segundos,
                # reproduzido com "database is locked" em outra conexão) e
                # no PostgreSQL segurando a trava game:{id} e uma conexão do
                # pool. Agora: grava o lance do jogador e COMMITA (guarda de
                # status + last_move_time, como no caminho de motor ocupado
                # da Beta 72), pensa FORA da transação e reaplica o lance do
                # bot numa segunda transação curta, conferindo que a partida
                # não mudou no meio (resgate do /state, desistência,
                # timeout ou takeback durante o pensamento devolvem o
                # estado verdadeiro, sem lance duplicado nem liquidação 2x).
                def _fresh_state_response(fresh_row):
                    return jsonify(_move_payload_from_row(fresh_row, time_initial))

                def _persisted_503():
                    # Beta 77: 503 já traz o estado gravado; o cliente não
                    # precisa de um /state extra para saber que o lance valeu.
                    # Beta 105 (MELHORIAS_300 #20): o 503 hardcodava
                    # draw_claimable=False — com tripla repetição já no
                    # tabuleiro gravado, o cliente recebia "não reivindicável"
                    # no exato momento em que o empate existia. Mesma conta
                    # do retorno normal do /move (game.py:2928).
                    _claim = claimable_draw_reason(board) if not is_over else None
                    return jsonify({
                        "error": "O motor de xadrez está temporariamente indisponível.",
                        "success": False, "move_persisted": True,
                        "bot_pending": True, "retry_after_ms": GAME_BOT_PENDING_RETRY_AFTER_MS, "server_time": time.time(),  # Beta 205/298
                        "fen": board.fen(), "history": history, "turn": next_turn,
                        "white_time": _bot_display_clock(
                            w_time, str(white_user).startswith('Bot:')),
                        "black_time": _bot_display_clock(
                            b_time, str(black_user).startswith('Bot:')),
                        "status": "active", "winner": None,
                        "termination_reason": None, "bot_move": None,
                        "game_over": False, "draw_claimable": bool(_claim),
                        "draw_claim_reason": _claim[1] if _claim else None,
                        "draw_offered_by": None, "takeback_requested_by": None,
                        "earned_coins": 0, "missions_completed": [],
                        "rating_change": 0, "new_rating": None,
                        "classic_rating_change": 0,
                    }), 503

                player_last_move_time = last_move_time
                claimed_player = conn.execute("""
                    UPDATE games SET fen = ?, history = ?, turn = ?, white_time = ?,
                                     black_time = ?, last_move_time = ?,
                                     lag_credit_white = ?, lag_credit_black = ?,
                                     draw_offered_by = NULL, takeback_requested_by = NULL,
                                     updated_at = CURRENT_TIMESTAMP
                    WHERE CAST(id AS TEXT) = ? AND CAST(status AS TEXT) = 'active'
                      AND COALESCE(last_move_time, -1) = COALESCE(?, -1)
                """, (board.fen(), json.dumps(history), next_turn, w_time, b_time,
                      player_last_move_time, lag_credit_white, lag_credit_black,
                      game_id, orig_last_move_time))
                if claimed_player.rowcount < 1:
                    _restore_verified_delivery(gid, username, _verified_entry)
                    fresh = conn.execute(f"SELECT {_GAME_ROW_COLUMNS} FROM games WHERE CAST(id AS TEXT) = ?", (game_id,)).fetchone()
                    if fresh:
                        return _fresh_state_response(fresh)
                    return jsonify({"error": "Esta partida não está ativa."}), 400
                conn.commit()
                # Beta 77: lease por partida + conexão devolvida ao pool
                # durante o pensamento. Sem isso, o resgate duplicava a
                # chamada ao motor e o PostgreSQL perdia uma conexão do
                # pool por até ~4 s a cada lance de bot.
                _lease_token = _claim_bot_thinking(game_id)  # Beta 117
                if not _lease_token:
                    return _persisted_503()
                conn.close()
                bot_think_start = time.time()
                try:
                    # Beta 72/77: motor ocupado/falhando/inválido não vira
                    # lance aleatório nem 500. O lance do jogador já está
                    # gravado e o 503 traz esse estado para o cliente.
                    bot_uci, think_ms = _validated_bot_result(board, _bot_move_strict(board, bot_rating, remaining_time=bot_time, lease_game_id=game_id, lease_token=_lease_token))
                except EngineBusyError:
                    _release_bot_thinking(game_id, _lease_token)
                    return _persisted_503()
                except RuntimeError as _exc:
                    # Beta 290: falha real do motor em bot FRACO casual
                    # (sem selo/Bermuda/rating) cai p/ lance legal em
                    # vez de travar a partida; com selo/Bermuda/rating
                    # ou bot forte (EngineBusy acima), 503/resgate --
                    # nunca aleatorio disfarcado onde vale algo.
                    if bot_rating >= 1320 or not _engine_unavailable(_exc):
                        _release_bot_thinking(game_id, _lease_token)
                        return _persisted_503()
                    bot_uci = random.choice(list(board.legal_moves)).uci()
                    think_ms = 0
                try:
                    conn = get_db_connection()
                    reopened_conn = True
                except Exception:
                    _release_bot_thinking(game_id, _lease_token)
                    return _persisted_503()

                @after_this_request
                def _close_reopened_connection(response):
                    try:
                        conn.close()
                    except Exception:
                        pass
                    return response
                # O relógio do bot é descontado pelo tempo real gasto pensando; se a bandeira cai
                # antes do lance ficar pronto, o bot perde por tempo (regra FIDE 6.9) e o lance não vale.
                # Beta 289 (500#110): a espera na fila do motor tambem sai do relogio (antes o
                # desconto parava em ~5 s e o excedente era presenteado); so pane do servidor
                # acima do teto de sanidade de 10 s nao flagra o bot (ver _bot_clock_elapsed).
                bot_real_elapsed = _bot_clock_elapsed(bot_think_start, think_ms)  # Beta 289 (500#110): tempo real, sem presente de fila
                if bot_uci and time_initial > 0 and bot_clock_expired(bot_clock - bot_real_elapsed):  # Beta 346: estourou pensando = timeout, mate nao vale
                    bot_flagged = True
                    bot_uci = None
                # Segunda transação curta: só reaplica se a partida é ainda
                # exatamente a que gravamos (ativa, vez do bot, mesmo
                # histórico terminando no lance do jogador e mesmo
                # last_move_time). Qualquer mudança no meio devolve o
                # estado verdadeiro sem aplicar o lance pensado.
                begin_scoped_transaction(conn, f"game:{game_id}")
                fresh = conn.execute(f"SELECT {_GAME_ROW_COLUMNS} FROM games WHERE CAST(id AS TEXT) = ?", (game_id,)).fetchone()
                if not fresh:
                    _release_bot_thinking(game_id, _lease_token)
                    return jsonify({"error": "Partida não encontrada."}), 404
                fresh_history = _normalize_history(fresh['history'])
                # Beta 77: comparação completa, não só tamanho/último UCI.
                # FEN, histórico inteiro, participantes e identidade do
                # bot precisam ser exatamente os que gravamos; empate e
                # takeback criados durante o pensamento são preservados
                # no UPDATE final (não entram nesta comparação).
                still_same = (
                    _as_text(fresh['status']) == 'active'  # Beta 102
                    and _effective_turn(fresh) == next_turn  # Beta 100/121: vez do FEN
                    and _as_text(fresh['fen']) == board.fen()  # Beta 100
                    and fresh_history == _normalize_history(history)
                    and _as_text(fresh['white_user']) == white_user  # Beta 102
                    and _as_text(fresh['black_user']) == black_user
                    and _as_text(fresh['game_type']) == game_type
                    and _safe_int(fresh['rated'], 0) == _safe_int(rated, 0)
                    and _as_text(fresh['classic_mode']) == _as_text(classic_mode)  # Beta 100
                    and _safe_int(fresh['bot_number'], 0) == bot_number
                    and _safe_int(fresh['bot_rating'], 0) == bot_rating
                    and _safe_int(fresh['classic_bot_number'], 0) == classic_bot_number
                    and _epoch_seconds(fresh['last_move_time'], -1) == _epoch_seconds(player_last_move_time, -1)
                )
                if not still_same:
                    _release_bot_thinking(game_id, _lease_token)
                    return _fresh_state_response(fresh)
                fresh_board = _safe_board(fresh['fen'], fresh_history)
                if fresh_board is None or ('w' if fresh_board.turn == chess.WHITE else 'b') != next_turn:
                    _release_bot_thinking(game_id, _lease_token)
                    return _fresh_state_response(fresh)
                _release_bot_thinking(game_id, _lease_token)
                board = fresh_board
                history = fresh_history
                response_draw_offered_by = _as_text(fresh['draw_offered_by']) or None  # Beta 168 (300#51)
                response_takeback_requested_by = _as_text(fresh['takeback_requested_by']) or None
                w_time = _capped_clock(fresh['white_time'], 0)  # Beta 121
                b_time = _capped_clock(fresh['black_time'], 0)  # Beta 121
                orig_last_move_time = fresh['last_move_time']
            if bot_flagged:
                is_over, end_status = True, 'timeout'
                winner, reason = check_timeout_fide(board, bot_color_name)
                if bot_color_name == 'white':
                    w_time = 0.0
                else:
                    b_time = 0.0
                last_move_time = time.time()
            elif bot_uci:
                bot_obj = chess.Move.from_uci(bot_uci)
                bot_san = board.san(bot_obj)
                board.push(bot_obj)
                history.append({"uci": bot_uci, "san": bot_san, "turn": next_turn})
                bot_moved = {"uci": bot_uci, "san": bot_san, "think_time_ms": think_ms}

                if next_turn == 'w':
                    w_time = w_time - bot_real_elapsed + time_increment  # Beta 129 (500#106)
                else:
                    b_time = b_time - bot_real_elapsed + time_increment  # Beta 129 (500#106)
                history[-1].update({"white_time": round(w_time, GAME_HISTORY_CLOCK_DECIMALS), "black_time": round(b_time, GAME_HISTORY_CLOCK_DECIMALS)})

                next_turn = 'w' if board.turn == chess.WHITE else 'b'
                last_move_time = time.time()
                is_over, end_status, winner, reason = check_fide_end_conditions(board)

        earned_coins = 0
        missions_completed = []
        classic_rating_change = 0
        fide_delta = 0
        new_user_rating = None

        if is_over:
            # Beta 57: UPDATE final guardado pelo last_move_time lido no início
            # (o bot pode ter pensado por segundos; nesse meio o /state pode
            # ter encerrado a partida). Sem casar, nada liquida aqui e a
            # resposta mostra o estado verdadeiro já gravado.
            claimed_final = conn.execute("""
                UPDATE games SET fen = ?, history = ?, turn = ?, status = ?, winner = ?,
                                 termination_reason = ?, white_time = ?, black_time = ?, last_move_time = ?,
                                 lag_credit_white = ?, lag_credit_black = ?,
                                 draw_offered_by = NULL, takeback_requested_by = NULL,
                                 updated_at = CURRENT_TIMESTAMP
                WHERE CAST(id AS TEXT) = ? AND CAST(status AS TEXT) = 'active' AND COALESCE(last_move_time, -1) = COALESCE(?, -1)
            """, (board.fen(), json.dumps(history), next_turn, end_status, winner, reason, w_time, b_time, last_move_time, lag_credit_white, lag_credit_black, game_id, orig_last_move_time))
            if claimed_final.rowcount < 1:
                fresh = conn.execute(f"SELECT {_GAME_ROW_COLUMNS} FROM games WHERE CAST(id AS TEXT) = ?", (game_id,)).fetchone()
                if fresh:
                    _restore_verified_delivery(gid, username, _verified_entry)
                    return jsonify(_move_payload_from_row(fresh, time_initial))

            tc_mode = categorize_time_control(time_initial, time_increment)

            if game_type == 'bot' and winner:
                player_is_white = (white_user == username)
                player_won = (winner == 'white' and player_is_white) or (winner == 'black' and not player_is_white)
                is_draw = (winner == 'draw')
                res_key = 'win' if player_won else ('draw' if is_draw else 'loss')

                earned_coins = award_bot_coins(conn, game_id, username, winner, player_is_white, time_initial, time_increment)

                if player_won and bot_seal and not _current_game_is_restored(conn, game_id):
                    award_bot_seal_if_earned(conn, username, bot_seal)

                # Beta 155 (300#44): sem calibracao 1, o fim contra bot nao
                # mexe no rating online (era sempre (0, None) atras da flag).
                fide_delta, new_user_rating = 0, None
                missions_completed = update_bot_missions_for_result(
                    conn, game_type, white_user, black_user, bot_rating,
                    time_initial, time_increment, winner, end_status, history, game_id=game_id)
                classic_rating_change = update_classic_rating_result(
                    conn, game_type, classic_mode, classic_bot_number,
                    bot_rating or 0, white_user, black_user, winner, game_id=game_id)

            elif game_type == 'pvp' and winner:
                earned_coins = award_pvp_coins(conn, game_id, white_user, black_user, winner, time_initial, time_increment, username)
                update_pvp_game_ratings(conn, white_user, black_user, winner, game_id=game_id)
        else:
            # Beta 57: idem — o lance só grava se a partida continua ativa e
            # intocada desde a leitura; senão devolve o estado verdadeiro.
            # Beta 77: empate/takeback não são tocados aqui. Os antigos já
            # foram limpos ao gravar o lance do jogador; o que estiver na
            # linha agora foi criado durante o pensamento e deve ficar.
            claimed_move = conn.execute("""
                UPDATE games SET fen = ?, history = ?, turn = ?, white_time = ?, black_time = ?,
                                 last_move_time = ?, lag_credit_white = ?, lag_credit_black = ?,
                                 updated_at = CURRENT_TIMESTAMP
                WHERE CAST(id AS TEXT) = ? AND CAST(status AS TEXT) = 'active' AND COALESCE(last_move_time, -1) = COALESCE(?, -1)
            """, (board.fen(), json.dumps(history), next_turn, w_time, b_time, last_move_time, lag_credit_white, lag_credit_black, game_id, orig_last_move_time))
            if claimed_move.rowcount < 1:
                fresh = conn.execute(f"SELECT {_GAME_ROW_COLUMNS} FROM games WHERE CAST(id AS TEXT) = ?", (game_id,)).fetchone()
                if fresh:
                    _restore_verified_delivery(gid, username, _verified_entry)
                    return jsonify(_move_payload_from_row(fresh, time_initial))
            if game_type != 'bot':
                # PvP: mover limpa oferta/pedido antigos (sem pensamento
                # no meio, nada novo pode ter surgido sob a trava do jogo).
                conn.execute("UPDATE games SET draw_offered_by = NULL, takeback_requested_by = NULL WHERE CAST(id AS TEXT) = ?", (game_id,))
                response_draw_offered_by = None
                response_takeback_requested_by = None

    if reopened_conn:
        # Beta 77: a segunda transação vive numa conexão nova; o contexto
        # original já foi devolvido durante o pensamento.
        conn.commit()
    _draw_claim = claimable_draw_reason(board) if not is_over else None  # Beta 132 (500#194)
    return jsonify({
        "success": True,
        "fen": board.fen(),
        "history": history,
        "turn": next_turn,
        # Beta 116: relógio gravado negativo não vai ao payload.
        "white_time": _bot_display_clock(
            w_time, str(white_user).startswith('Bot:')),
        "black_time": _bot_display_clock(
            b_time, str(black_user).startswith('Bot:')),
        "status": end_status if is_over else "active",
        "winner": winner,
        "termination_reason": reason,
        "bot_move": bot_moved,
        "bot_pending": False,
        "server_time": time.time(),  # Beta 298
        "draw_offered_by": None if is_over else response_draw_offered_by,
        "takeback_requested_by": None if is_over else response_takeback_requested_by,
        "game_over": is_over,
        # Beta 132 (500#194): razao de empate calculada uma vez so.
        "draw_claimable": bool(_draw_claim),
        "draw_claim_reason": _draw_claim[1] if _draw_claim else None,
        "earned_coins": earned_coins,
        "missions_completed": missions_completed,
        "rating_change": fide_delta,
        "new_rating": new_user_rating,
        "classic_rating_change": classic_rating_change
    })

@game_bp.route('/game/<game_id>/resign', methods=['POST'])
@rate_limit(max_requests=GAME_RESIGN_RATE_LIMIT, window_seconds=GAME_RATE_WINDOW_SECONDS)
def game_resign(game_id):

    """Desiste da partida ativa e liquida o resultado. Acesso: participante da partida (conta ou
    convidado dono contra bot).
    """
    with get_db() as conn:
        begin_scoped_transaction(conn, f"game:{game_id}")
        username = resolve_game_actor(conn, game_id)  # Beta 135 (500#154)
        if not username:
            return jsonify({"error": "Autenticação necessária para desistir com uma conta registrada."}), 401
        row = conn.execute(f"SELECT {_GAME_ROW_COLUMNS} FROM games WHERE CAST(id AS TEXT) = ?", (game_id,)).fetchone()
        if not row:
            return jsonify({"error": "Partida não encontrada."}), 404

        white_user = _as_text(row['white_user'])  # Beta 101: BLOB não casava o participante
        black_user = _as_text(row['black_user'])
        status = _as_text(row['status'])  # Beta 102: status em BLOB não casava 'active'/'waiting'
        game_type = _as_text(row['game_type'])  # Beta 100
        rated = _safe_int(row['rated'], 0)  # Beta 89: texto '0' não conta como ranqueada
        history = _normalize_history(row['history'])

        if status != 'active':
            return jsonify({"error": "Partida não está ativa."}), 400

        if username == white_user:
            winner = 'black'
            reason = f"Vitória das Pretas por desistência de {white_user}."
        elif username == black_user:
            winner = 'white'
            reason = f"Vitória das Brancas por desistência de {black_user}."
        else:
            return jsonify({"error": "Você não é participante desta partida."}), 403
        # Beta 103 (MELHORIAS_300 #2): bandeira caída do lado da vez liquida
        # ANTES da desistência — desistir com o adversário já estourado no
        # relógio entregava a vitória a ele (reproduzido em test_beta103).
        flag_settled = _settle_expired_clock(conn, game_id, row, username)
        if flag_settled is not None:
            return flag_settled
        # Beta 55: _safe_board como nos demais fins (Beta 52). Com o
        # construtor estrito, histórico divergente do FEN fazia a desistência
        # contra rei pelado contar como vitória do adversário em vez de
        # empate (reproduzido em test_beta55: resign contra rei pelado do
        # bot liquidava como derrota).
        resign_board = _safe_board(row['fen'], history)
        if resign_board is not None and not mate_possible(
                resign_board, chess.WHITE if winner == 'white' else chess.BLACK):
            winner = 'draw'
            reason = 'Empate: o adversário não tem como dar xeque-mate por nenhuma sequência legal.'

        # Beta 57/78: UPDATE guardado por status='active' + last_move_time
        # (Beta 78: o resgate do bot no /state não toma a trava game:{id}; sem
        # a guarda, ele podia commitar entre a leitura e este UPDATE e a
        # desistência liquidava sobre a posição velha, no PostgreSQL.)
        # O poll /state não toma a trava por jogo (game:{id}) e pode liquidar
        # um timeout entre a leitura acima e este UPDATE; sem a guarda, a
        # desistência sobrescrevia o fim já liquidado e pagava os dois
        # vencedores (reproduzido em test_beta57). Se não casou, outro caminho
        # já encerrou: devolve o estado verdadeiro, sem liquidar de novo.
        # Beta 102: CAST(status AS TEXT) casa status gravado em BLOB (guarda antiga não casava e nada liquidava)
        claimed = conn.execute("""
            UPDATE games SET status = 'resigned', winner = ?, termination_reason = ?, draw_offered_by = NULL, takeback_requested_by = NULL, updated_at = CURRENT_TIMESTAMP
            WHERE CAST(id AS TEXT) = ? AND CAST(status AS TEXT) = 'active' AND COALESCE(last_move_time, -1) = COALESCE(?, -1)
        """, (winner, reason, game_id, row['last_move_time']))
        if claimed.rowcount < 1:
            # Beta 298: o bot pode ter jogado entre leitura e UPDATE
            # (last_move_time mudou) com a partida ainda ativa: a
            # guarda antiga devolvia success/game_over com status
            # active e o relogio seguia caindo. Desistir continua
            # valido apos o lance do bot: segunda reivindicacao so
            # por status; so devolve estado se outro fim liquidou.
            claimed = conn.execute("""
                UPDATE games SET status = 'resigned', winner = ?, termination_reason = ?, draw_offered_by = NULL, takeback_requested_by = NULL, updated_at = CURRENT_TIMESTAMP
                WHERE CAST(id AS TEXT) = ? AND CAST(status AS TEXT) = 'active'
            """, (winner, reason, game_id))
        if claimed.rowcount < 1:
            fresh = conn.execute("SELECT status, winner, termination_reason FROM games WHERE CAST(id AS TEXT) = ?", (game_id,)).fetchone()
            if fresh and _as_text(fresh['status']) != 'active':
                return jsonify({"success": True, "status": _as_text(fresh['status']), "winner": _as_text(fresh['winner']) or None,
                                "reason": _as_text(fresh['termination_reason']), "earned_coins": 0,  # Beta 102: fresh em BLOB derrubava o jsonify
                                "missions_completed": [], "rating_change": 0, "new_rating": None,
                                "classic_rating_change": 0, "game_over": True})
            return jsonify({"error": "Esta partida não está ativa."}), 400

        missions_completed = update_bot_missions_for_result(
            conn, game_type, white_user, black_user, _safe_int(row['bot_rating'], 0),
            _clamp_time_initial(row['time_initial']), _clamp_time_increment(row['time_increment']), winner, 'resigned', history, game_id=game_id)
        # Beta 155 (300#44): sem calibracao 1, o fim contra bot nao
        # mexe no rating online (era sempre (0, None) atras da flag).
        rating_change, new_user_rating = 0, None
        classic_rating_change = update_classic_rating_result(
            conn, game_type, _as_text(row['classic_mode']), _safe_int(row['classic_bot_number'], 0),  # Beta 100
            _safe_int(row['bot_rating'], 0), white_user, black_user, winner, game_id=game_id)

        earned_coins = 0
        if game_type == 'bot':
            # Beta 55: desistir contra bot com rei pelado vira empate e paga
            # as moedas do empate, como nos demais fins (Beta 53); derrota
            # paga 0. Antes este ramo não pagava nada.
            earned_coins = award_bot_coins(conn, game_id, username, winner, username == white_user,
                                           _clamp_time_initial(row['time_initial']), _clamp_time_increment(row['time_increment']))
        if game_type == 'pvp':
            update_pvp_game_ratings(conn, white_user, black_user, winner, game_id=game_id)
            earned_coins = award_pvp_coins(conn, game_id, white_user, black_user, winner, _clamp_time_initial(row['time_initial']), _clamp_time_increment(row['time_increment']), username)

    return jsonify({"success": True, "status": "resigned", "winner": winner, "reason": reason, "earned_coins": earned_coins, "missions_completed": missions_completed, "rating_change": rating_change, "new_rating": new_user_rating, "classic_rating_change": classic_rating_change})


@game_bp.route('/game/<game_id>/claim_draw', methods=['POST'])
@rate_limit(max_requests=GAME_CLAIM_DRAW_RATE_LIMIT, window_seconds=GAME_RATE_WINDOW_SECONDS)
def game_claim_draw(game_id):
    """Reivindica empate por tripla repetição/50 lances.

    Beta 138 (500#115): aceita `intended_move` (UCI) — regra FIDE de
    reivindicar ANTES de jogar o lance que completa a tripla
    repeticao ou os 50 lances. O lance pretendido nao e aplicado;
    so precisa ser legal e produzir a condicao na posicao seguinte
    (mate/afogamento nao vira empate: claimable devolve None).

    Acesso: participante da partida (conta ou convidado dono contra bot), na sua vez de reivindicar.
    """
    with get_db() as conn:
        begin_scoped_transaction(conn, f"game:{game_id}")
        username = resolve_game_actor(conn, game_id)  # Beta 135 (500#154)
        if not username:
            return jsonify({"error": "Autenticação necessária para reivindicar empate."}), 401
        row = conn.execute(f"SELECT {_GAME_ROW_COLUMNS} FROM games WHERE CAST(id AS TEXT) = ?", (game_id,)).fetchone()
        if not row:
            return jsonify({"error": "Partida não encontrada."}), 404
        white_user, black_user = _as_text(row['white_user']), _as_text(row['black_user'])  # Beta 101: BLOB não casava o participante
        if _as_text(row['status']) != 'active':  # Beta 102
            return jsonify({"error": "Partida não está ativa."}), 400
        if username not in (white_user, black_user):
            return jsonify({"error": "Você não é participante desta partida."}), 403
        # Beta 72: bandeira do lado da vez liquida timeout antes do claim.
        expired_response = _settle_expired_clock(conn, game_id, row, username)
        if expired_response:
            return expired_response
        _eff_turn = _effective_turn(row)  # Beta 100: BLOB/inválido decidia pelo lado errado
        if _eff_turn is None:
            return jsonify({"error": "Registro da partida inconsistente; recarregue a página."}), 409
        turn_user = white_user if _eff_turn == 'w' else black_user
        if username != turn_user:
            return jsonify({"error": "Só o jogador da vez pode reivindicar o empate."}), 403
        history = _normalize_history(row['history'])
        # Beta 52: sem histórico íntegro a tripla repetição não se confirma;
        # o tabuleiro do FEN ainda sustenta a regra dos 50 lances. Nada de 500.
        board = _safe_board(row['fen'], history)
        if board is None:
            return jsonify({"error": "Registro da partida inconsistente; recarregue a página."}), 409
        claimable = claimable_draw_reason(board)
        if not claimable:
            _intended = _text_field(
                _json_dict(request.get_json(silent=True)).get('intended_move')
            ).strip().lower()
            if has_uci_format(_intended):
                _move = chess.Move.from_uci(_intended)
                if board.is_legal(_move):
                    _after = board.copy()
                    _after.push(_move)
                    claimable = claimable_draw_reason(_after)
            if not claimable:
                return jsonify({"error": "A posição ainda não repetiu três vezes e a regra dos 50 lances não foi atingida."}), 400
        end_status, reason = claimable
        # Beta 57: rowcount conferido — se o /state já encerrou a partida
        # entre a leitura e este UPDATE, nada liquida de novo.
        # Beta 78: guarda last_move_time (mesma corrida do resign acima).
        claimed_draw = conn.execute(
            "UPDATE games SET status = ?, winner = 'draw', termination_reason = ?, draw_offered_by = NULL, takeback_requested_by = NULL, updated_at = CURRENT_TIMESTAMP WHERE CAST(id AS TEXT) = ? AND CAST(status AS TEXT) = 'active' AND COALESCE(last_move_time, -1) = COALESCE(?, -1)",
            (end_status, reason, game_id, row['last_move_time']))
        if claimed_draw.rowcount < 1:
            fresh = conn.execute("SELECT status, winner, termination_reason FROM games WHERE CAST(id AS TEXT) = ?", (game_id,)).fetchone()
            if fresh:
                return jsonify({"success": True, "status": _as_text(fresh['status']), "winner": _as_text(fresh['winner']) or None,
                                "reason": _as_text(fresh['termination_reason']), "earned_coins": 0,  # Beta 102
                                "missions_completed": [], "rating_change": 0, "new_rating": None,
                                "classic_rating_change": 0, "game_over": True})
            return jsonify({"error": "Esta partida não está ativa."}), 400
        earned_coins = 0
        missions_completed = []
        rating_change, new_user_rating, classic_rating_change = 0, None, 0
        if _as_text(row['game_type']) == 'bot':  # Beta 100
            earned_coins = award_bot_coins(conn, game_id, username, 'draw', username == white_user,
                                           _clamp_time_initial(row['time_initial']), _clamp_time_increment(row['time_increment']))
            # Beta 155 (300#44): sem calibracao 1, o fim contra bot nao
            # mexe no rating online (era sempre (0, None) atras da flag).
            rating_change, new_user_rating = 0, None
            missions_completed = update_bot_missions_for_result(
                conn, _as_text(row['game_type']), white_user, black_user, _safe_int(row['bot_rating'], 0),  # Beta 100
                _clamp_time_initial(row['time_initial']), _clamp_time_increment(row['time_increment']), 'draw', end_status, history, game_id=game_id)
            classic_rating_change = update_classic_rating_result(
                conn, row['game_type'], _as_text(row['classic_mode']), _safe_int(row['classic_bot_number'], 0),  # Beta 100
                _safe_int(row['bot_rating'], 0), white_user, black_user, 'draw', game_id=game_id)
        elif _as_text(row['game_type']) == 'pvp':  # Beta 100
            update_pvp_game_ratings(conn, white_user, black_user, 'draw', game_id=game_id)
            earned_coins = award_pvp_coins(conn, game_id, white_user, black_user, 'draw',
                                           _clamp_time_initial(row['time_initial']), _clamp_time_increment(row['time_increment']), username)
    return jsonify({"success": True, "status": end_status, "winner": "draw", "reason": reason,
                    "earned_coins": earned_coins, "missions_completed": missions_completed,
                    "rating_change": rating_change, "new_rating": new_user_rating,
                    "classic_rating_change": classic_rating_change})

@game_bp.route('/game/<game_id>/draw_offer', methods=['POST'])
@rate_limit(max_requests=GAME_DRAW_OFFER_RATE_LIMIT, window_seconds=GAME_RATE_WINDOW_SECONDS)
def game_draw_offer(game_id):
    """Oferece, aceita ou recusa empate conforme a acao. Acesso: participante da partida (conta ou
    convidado dono contra bot).
    """
    data = _json_dict(request.get_json(silent=True))  # Beta 95: corpo não-objeto não é 500
    # Beta 116: action não-texto (dict/lista) vira '' e cai no 400 de
    # ação inválida; antes, contra o bot, devolvia 200 de recusa.
    action = _text_field(data.get('action', 'offer')).strip().lower()

    with get_db() as conn:
        begin_scoped_transaction(conn, f"game:{game_id}")
        username = resolve_game_actor(conn, game_id)  # Beta 135 (500#154)
        if not username:
            return jsonify({"error": "Autenticação necessária para alterar uma partida de conta registrada."}), 401
        row = conn.execute(f"SELECT {_GAME_ROW_COLUMNS} FROM games WHERE CAST(id AS TEXT) = ?", (game_id,)).fetchone()
        if not row:
            return jsonify({"error": "Partida não encontrada."}), 404

        white_user = _as_text(row['white_user'])  # Beta 101: BLOB não casava o participante
        black_user = _as_text(row['black_user'])
        status = _as_text(row['status'])  # Beta 102: status em BLOB não casava 'active'/'waiting'
        game_type = _as_text(row['game_type'])  # Beta 100
        draw_offered_by = _as_text(row['draw_offered_by'])  # Beta 102
        fen = _as_text(row['fen'])  # Beta 100
        rated = _safe_int(row['rated'], 0)  # Beta 89: texto '0' não conta como ranqueada
        history = _normalize_history(row['history'])

        if status != 'active':
            return jsonify({"error": "Partida não está ativa."}), 400
        if username not in (white_user, black_user):
            return jsonify({"error": "Você não é participante desta partida."}), 403
        # Beta 121: game_type desconhecido nao cai no ramo PvP de empate.
        if game_type not in ('pvp', 'bot'):
            return jsonify({"error": "Registro da partida inconsistente; recarregue a página."}), 409
        # Beta 72: bandeira do lado da vez liquida timeout antes de
        # propor/aceitar/recusar empate.
        expired_response = _settle_expired_clock(conn, game_id, row, username)
        if expired_response:
            return expired_response

        opponent = black_user if username == white_user else white_user

        if action not in ('offer', 'accept', 'cancel', 'decline'):
            return jsonify({"error": "Ação inválida."}), 400

        if game_type == 'bot':
            # Beta 53: contra o bot só 'offer' propõe empate. Antes, qualquer
            # action ('cancel', 'decline') avaliava a aceitação do bot — um
            # 'cancel' podia consumir a proposta e até aceitar (reproduzido
            # em test_beta53: partida encerrada por um cancelamento).
            if action != 'offer':
                return jsonify({"success": True, "accepted": False, "message": "O Bot recusou a proposta de empate."})
            # Beta 52: material para a decisão do bot sai do FEN se o
            # histórico estiver divergente (ver _safe_board).
            board = _safe_board(fen, history)
            if board is None:
                return jsonify({"error": "Registro da partida inconsistente; recarregue a página."}), 409
            # Beta 168 (300#51): colunas garantidas; valor texto/NULL segue
            # saneado e negativo nao fura o limite (Beta 80).
            draw_count = max(0, _safe_int(row['draw_offer_count'], 0))
            draw_history_len = _safe_int(row['draw_offer_history_len'], -1)
            # Beta 131: posição conta meios-lances VÁLIDOS — entrada sem
            # UCI no histórico corrompido não é lance nem destrava
            # proposta nova nem conta para os 10 do aceite abaixo.
            valid_plies = _valid_plies(history)
            if draw_history_len == valid_plies:
                return jsonify({"success": True, "accepted": False, "message": "O Bot já respondeu nesta posição. Jogue um lance antes de propor de novo."})
            if draw_count >= GAME_BOT_DRAW_OFFER_MAX_COUNT:
                return jsonify({"success": True, "accepted": False, "message": "Limite de propostas de empate nesta partida atingido."})
            # Beta 78: contador guardado por last_move_time; se o resgate do
            # bot moveu no meio, a proposta não vale sobre a posição velha.
            counted = conn.execute(
                "UPDATE games SET draw_offer_count = ?, draw_offer_history_len = ? WHERE CAST(id AS TEXT) = ? AND CAST(status AS TEXT) = 'active' AND COALESCE(last_move_time, -1) = COALESCE(?, -1)",
                (min(GAME_BOT_DRAW_OFFER_MAX_COUNT, draw_count + 1), valid_plies, game_id, row['last_move_time'])  # Beta 193 (300#100): teto nomeado, mesmo valor; Beta 131: lances válidos
            )
            if counted.rowcount < 1:
                return jsonify({"success": True, "accepted": False, "message": "A posição mudou; proponha o empate de novo."})
            # Beta 129 (500#113): sorteio com segredo do servidor
            # (secrets), nao hash publico previsivel pelo jogador. Os
            # guardas de contagem/posicao impedem re-rolar na posicao.
            digest = secrets.token_bytes(GAME_BOT_DRAW_DIGEST_BYTES)  # Beta 211 (300#100): tamanho nomeado, mesmo valor
            values = {chess.PAWN: 1, chess.KNIGHT: 3, chess.BISHOP: 3, chess.ROOK: 5, chess.QUEEN: 9}
            material = sum(values.get(piece.piece_type, 0) * (1 if piece.color == chess.WHITE else -1)
                           for piece in board.piece_map().values())
            bot_is_white = _as_text(white_user).startswith('Bot:')  # Beta 93: BLOB não estoura 500 no empate
            bot_material = material if bot_is_white else -material
            # Beta 129 (500#114): poucas pecas so aceita sem vantagem
            # material (K+Q x K nao e empate oferecido ao bot).
            # Beta 193 (300#100): limiares nomeados, mesmos valores.
            bot_accepts = (board.is_insufficient_material() or (valid_plies >= GAME_BOT_DRAW_MIN_VALID_PLIES and (  # Beta 131: lances válidos
                           (len(board.piece_map()) <= GAME_BOT_DRAW_FEW_PIECES_MAX and bot_material <= GAME_BOT_DRAW_NOT_AHEAD_MATERIAL_MAX)
                           or bot_material <= GAME_BOT_DRAW_BEHIND_MATERIAL_MAX or (bot_material <= GAME_BOT_DRAW_NOT_AHEAD_MATERIAL_MAX and digest[0] < GAME_BOT_DRAW_EVEN_DIGEST_MAX)
                           or (bot_material <= GAME_BOT_DRAW_AHEAD_MATERIAL_MAX and digest[0] < GAME_BOT_DRAW_AHEAD_DIGEST_MAX))))
            if bot_accepts:
                reason = "Empate aceito pelo Bot por mútuo acordo."
                # Beta 57: aceite só vale (e só liquida) se este UPDATE encerra
                # a partida; se o /state já encerrou, devolve o estado real.
                claimed_bot_draw = conn.execute("UPDATE games SET status = 'draw_agreed', winner = 'draw', termination_reason = ?, draw_offered_by = NULL, takeback_requested_by = NULL, updated_at = CURRENT_TIMESTAMP WHERE CAST(id AS TEXT) = ? AND CAST(status AS TEXT) = 'active' AND COALESCE(last_move_time, -1) = COALESCE(?, -1)", (reason, game_id, row['last_move_time']))
                if claimed_bot_draw.rowcount < 1:
                    fresh = conn.execute("SELECT status, winner, termination_reason FROM games WHERE CAST(id AS TEXT) = ?", (game_id,)).fetchone()
                    if fresh:
                        return jsonify({"success": True, "accepted": False, "status": _as_text(fresh['status']),
                                        "winner": _as_text(fresh['winner']), "reason": _as_text(fresh['termination_reason']),
                                        "earned_coins": 0, "missions_completed": [], "rating_change": 0,
                                        "new_rating": None, "classic_rating_change": 0, "game_over": True})
                    return jsonify({"error": "Partida não está ativa."}), 400
                # Beta 155 (300#44): sem calibracao 1, o fim contra bot nao
                # mexe no rating online (era sempre (0, None) atras da flag).
                rating_change, new_rating = 0, None
                classic_rating_change = update_classic_rating_result(
                    conn, game_type, _as_text(row['classic_mode']), _safe_int(row['classic_bot_number'], 0),  # Beta 100
                    _safe_int(row['bot_rating'], 0), white_user, black_user, 'draw', game_id=game_id)
                missions_completed = update_bot_missions_for_result(
                    conn, game_type, white_user, black_user, _safe_int(row['bot_rating'], 0),
                    _clamp_time_initial(row['time_initial']), _clamp_time_increment(row['time_increment']), 'draw', 'draw_agreed', history, game_id=game_id)
                earned_coins = award_bot_coins(conn, game_id, username, 'draw', username == white_user, _clamp_time_initial(row['time_initial']), _clamp_time_increment(row['time_increment']))
                return jsonify({"success": True, "accepted": True, "status": "draw_agreed", "reason": reason, "rating_change": rating_change, "new_rating": new_rating, "classic_rating_change": classic_rating_change, "missions_completed": missions_completed, "earned_coins": earned_coins})
            else:
                return jsonify({"success": True, "accepted": False, "message": "O Bot recusou a proposta de empate."})

        if action == 'offer':
            # Beta 131 (500#185): cooldown após recusa — a recusa grava
            # os meios-lances válidos em draw_offer_history_len (coluna
            # livre no PvP; padrão -1 = nunca recusado) e nova oferta só
            # com 2+ meios-lances válidos desde então. Valor corrompido
            # à frente do histórico é ignorado (não trava para sempre).
            _declined_at = _safe_int(row['draw_offer_history_len'], -1)  # Beta 168 (300#51): coluna garantida
            _valid_now = _valid_plies(history)
            if 0 <= _declined_at <= _valid_now and _valid_now - _declined_at < GAME_DRAW_DECLINE_COOLDOWN_MIN_PLIES:  # Beta 210 (300#100): cooldown nomeado, mesmo valor
                return jsonify({"error": "Aguarde pelo menos dois meios-lances após a recusa para propor empate de novo."}), 409
            if draw_offered_by == opponent:
                return jsonify({"error": "O adversário já propôs empate. Aceite ou recuse a proposta dele."}), 409
            else:
                # Beta 79: confere rowcount como no aceite — se o /state
                # encerrou a partida no meio (PostgreSQL), não responde sucesso.
                # Beta 128 (500#157): guarda pelo valor observado da
                # proposta — escritor sem a trava não é sobrescrito.
                offered = conn.execute("UPDATE games SET draw_offered_by = ? WHERE CAST(id AS TEXT) = ? AND CAST(status AS TEXT) = 'active' AND COALESCE(CAST(draw_offered_by AS TEXT), '') = COALESCE(?, '')", (username, game_id, draw_offered_by or None))
                if offered.rowcount < 1:
                    return jsonify({"error": "A partida não está mais ativa."}), 409
                return jsonify({"success": True, "message": "Proposta de empate enviada ao adversário."})

        elif action == 'accept':
            if draw_offered_by == opponent:
                reason = "Empate aceito por mútuo acordo."
                # Beta 57: idem ao aceite do bot — só liquida se o UPDATE
                # guardado encerrou a partida (o /state pode ter encerrado
                # antes, entre a leitura e aqui, no PostgreSQL).
                claimed_pvp_draw = conn.execute("UPDATE games SET status = 'draw_agreed', winner = 'draw', termination_reason = ?, draw_offered_by = NULL, takeback_requested_by = NULL, updated_at = CURRENT_TIMESTAMP WHERE CAST(id AS TEXT) = ? AND CAST(status AS TEXT) = 'active' AND CAST(draw_offered_by AS TEXT) = ?", (reason, game_id, opponent))  # Beta 128 (500#157)
                if claimed_pvp_draw.rowcount < 1:
                    fresh = conn.execute("SELECT status, winner, termination_reason FROM games WHERE CAST(id AS TEXT) = ?", (game_id,)).fetchone()
                    if fresh:
                        return jsonify({"success": True, "status": _as_text(fresh['status']), "winner": _as_text(fresh['winner']),
                                        "reason": _as_text(fresh['termination_reason']), "earned_coins": 0,
                                        "game_over": True})
                    return jsonify({"error": "Partida não está ativa."}), 400
                update_pvp_game_ratings(conn, white_user, black_user, 'draw', game_id=game_id)
                earned_coins = award_pvp_coins(conn, game_id, white_user, black_user, 'draw', _clamp_time_initial(row['time_initial']), _clamp_time_increment(row['time_increment']), username)
                return jsonify({"success": True, "status": "draw_agreed", "reason": reason, "earned_coins": earned_coins})
            else:
                return jsonify({"error": "Nenhuma proposta de empate pendente do adversário."}), 400

        elif action == 'cancel':
            if draw_offered_by != username:
                return jsonify({"error": "Você não tem proposta de empate pendente."}), 400
            cancelled = conn.execute("UPDATE games SET draw_offered_by = NULL WHERE CAST(id AS TEXT) = ? AND CAST(status AS TEXT) = 'active' AND CAST(draw_offered_by AS TEXT) = ?", (game_id, username))  # Beta 79; Beta 128 (500#157)
            if cancelled.rowcount < 1:
                return jsonify({"error": "A partida não está mais ativa."}), 409
            return jsonify({"success": True, "message": "Proposta de empate cancelada."})

        elif action == 'decline':
            if draw_offered_by != opponent:
                return jsonify({"error": "Nenhuma proposta de empate pendente do adversário."}), 400
            # Beta 131 (500#185): grava o ponto da recusa (meios-lances
            # válidos) na mesma escrita guardada, para o cooldown acima.
            declined = conn.execute("UPDATE games SET draw_offered_by = NULL, draw_offer_history_len = ? WHERE CAST(id AS TEXT) = ? AND CAST(status AS TEXT) = 'active' AND CAST(draw_offered_by AS TEXT) = ?", (_valid_plies(history), game_id, opponent))  # Beta 79; Beta 128 (500#157)
            if declined.rowcount < 1:
                return jsonify({"error": "A partida não está mais ativa."}), 409
            return jsonify({"success": True, "message": "Proposta de empate recusada."})

    return jsonify({"error": "Ação inválida."}), 400

PGN_RESULTS = {'white': '1-0', 'black': '0-1', 'draw': '1/2-1/2'}


def _pgn_header(value, fallback='?'):
    """Beta 126: valor de cabeçalho PGN sem quebra de linha/controle.

    Nome/motivo corrompidos no banco com '\n' quebravam o replay:
    em White/Black injetavam um cabeçalho falso no PGN exportado e
    em Termination o python-chess levanta ValueError (500). Aspas e
    barra também saem para o PGN abrir em qualquer ferramenta.
    """
    text = _as_text(value)
    text = ''.join(ch if ch.isprintable() and ch not in '"\\[]' else ' '
                   for ch in text)
    text = ' '.join(text.split())[:GAME_PGN_HEADER_MAX_CHARS].strip()
    return text or fallback


@game_bp.route('/game/<game_id>/replay', methods=['GET'])
@rate_limit(max_requests=GAME_REPLAY_RATE_LIMIT, window_seconds=GAME_RATE_WINDOW_SECONDS)
def game_replay(game_id):
    """Partida encerrada para rever lance a lance: lances (SAN), posições (FEN) e PGN completo. Acesso: logado; qualquer logado reve partida encerrada (espectador livre)."""
    viewer = session.get('username')
    if not viewer:
        return jsonify({"error": "Entre na sua conta para rever partidas."}), 401
    with get_db() as conn:
        # Beta 290: PGN/resumo com o nick ATUAL (display_name), nao o
        # username gravado na partida -- Gabriel trocou o nick e o
        # PGN saiu com o antigo. LEFT JOIN com fallback para bot e
        # conta excluida (sem linha em users), padrao do social.py.
        game = conn.execute(
            "SELECT games.id, games.white_user, games.black_user, games.game_type, games.time_initial, "
            "games.time_increment, games.history, games.status, games.winner, "
            "games.termination_reason, games.rated, games.classic_mode, games.created_at, "
            "white_acc.display_name AS white_display, black_acc.display_name AS black_display, "
            "white_acc.active_banner AS white_banner, black_acc.active_banner AS black_banner, "
            "white_acc.active_frame AS white_frame, black_acc.active_frame AS black_frame "
            "FROM games "
            "LEFT JOIN users white_acc ON CAST(white_acc.username AS TEXT) = CAST(games.white_user AS TEXT) "
            "LEFT JOIN users black_acc ON CAST(black_acc.username AS TEXT) = CAST(games.black_user AS TEXT) "
            "WHERE CAST(games.id AS TEXT) = ?", (game_id,)
        ).fetchone()
        if not game:
            return jsonify({"error": "Partida não encontrada."}), 404
        if _as_text(game['status']) not in FINISHED_STATUSES:  # Beta 115 fail-closed
            return jsonify({"error": "A partida ainda está em andamento."}), 409
        # Beta 159 (500#142): rever segue o espectador livre —
        # qualquer pessoa logada reve partida encerrada.

    # Beta 121: historico corrompido e 422, nao replay vazio com 200.
    if _history_is_corrupt(game['history']):
        return jsonify({"error": "O registro desta partida está incompleto."}), 422
    board = chess.Board()
    fens, sans, pgn_game = [board.fen()], [], chess.pgn.Game()
    node = pgn_game
    try:
        for item in _normalize_history(game['history']):
            move = chess.Move.from_uci(item['uci'])
            sans.append(board.san(move))
            board.push(move)
            fens.append(board.fen())
            node = node.add_variation(move)
    except (ValueError, KeyError, TypeError, AssertionError):
        return jsonify({"error": "O registro desta partida está incompleto."}), 422

    result = PGN_RESULTS.get(_as_text(game['winner']), '*')  # Beta 101: winner em BLOB virava '*' no PGN
    played_at = (_as_text(game['created_at']))[:GAME_PGN_DATE_PREFIX_CHARS].replace('-', '.') or '????.??.??'  # Beta 93: BLOB fatiado com replace(str) estourava 500
    # Beta 126: todo valor que vem do banco passa por _pgn_header
    # (newline corrompido injetava cabecalho/derrubava o replay).
    pgn_game.headers.update({
        "Event": "Capybara Chess", "Site": "capybarachess.onrender.com", "Date": _pgn_header(played_at, '????.??.??'), "Round": "1",
        "White": _pgn_header(game['white_display'] or game['white_user']), "Black": _pgn_header(game['black_display'] or game['black_user']), "Result": result,  # Beta 93; Beta 290 nick atual
        "TimeControl": f"{_clamp_time_initial(game['time_initial'])}+{_clamp_time_increment(game['time_increment'])}" if _clamp_time_initial(game['time_initial']) else "-",  # Beta 101/121: clamp
    })
    if _as_text(game['termination_reason']):
        pgn_game.headers["Termination"] = _pgn_header(game['termination_reason'])  # Beta 93/126
    pgn = str(pgn_game)
    return jsonify({
        "game": {
            # Beta 119: id em BLOB derrubava o replay (500 no jsonify)
            "id": _as_text(game['id']), "white": _as_text(game['white_user']), "black": _as_text(game['black_user']), "result": result,  # Beta 93
            # Beta 290: white/black seguem username (o cliente compara
            # com userData.username p/ orientacao); o titulo usa *_display.
            "white_display": _as_text(game['white_display'] or game['white_user']),
            "black_display": _as_text(game['black_display'] or game['black_user']),
            # Beta 294: capa atual dos dois no replay.
            "white_banner": _as_text(game['white_banner']),
            "black_banner": _as_text(game['black_banner']),
            "white_frame": _as_text(game['white_frame']),
            "black_frame": _as_text(game['black_frame']),
            "winner": _as_text(game['winner']), "status": _as_text(game['status']),
            "termination_reason": _as_text(game['termination_reason']), "played_at": _as_text(game['created_at']),
            "time_initial": _clamp_time_initial(game['time_initial'], GAME_PAYLOAD_DEFAULT_TIME_INITIAL_SECONDS), "time_increment": _clamp_time_increment(game['time_increment'], GAME_PAYLOAD_DEFAULT_TIME_INCREMENT_SECONDS),  # Beta 89/121: clamp
            "kind": 'bot' if _as_text(game['game_type']) == 'bot' else ('ranked' if _safe_int(game['rated'], 0) else ('bermuda' if _as_text(game['classic_mode']) else 'friendly')),  # Beta 89; Beta 93 (conf. 5x)
        },
        "moves": sans, "fens": fens, "pgn": pgn
    })


# Beta 72: trava em processo por partida durante o cálculo da análise
# (anti-stampede: N pedidos simultâneos da mesma partida calculavam N
# vezes no Stockfish). O registro guarda [lock, referências] e é limpo
# quando o último pedido sai, para não crescer sem limite.
_analysis_locks = {}
_analysis_locks_guard = threading.Lock()

# Beta 137 (500#363): teto GLOBAL de análises simultâneas. A trava
# por partida impedia duplicar a mesma análise, mas N partidas
# diferentes calculavam ao mesmo tempo disputando os slots do
# motor e a CPU do servidor. Acima do teto, a resposta é 503 imediata
# (sem enfileirar requisição até o timeout) com Retry-After e
# error_code estável "analysis_busy": o cliente traduz pelo código
# nos 7 idiomas quando quiser; a mensagem em português segue como
# fallback para cliente antigo.
# Beta 289 (500#204): analise opcional nunca ocupa todos os slots do
# motor — um slot fica sempre p/ lance de bot em partida (jogar vem
# antes de revisar). Com 2 slots, 1 analise por vez; servidor maior
# (ENGINE_SLOTS=4) libera 3.
_ANALYSIS_MAX_CONCURRENT = max(1, ENGINE_SLOTS - 1)
_ANALYSIS_BUSY_RETRY_AFTER_SECONDS = 10
_analysis_semaphore = threading.BoundedSemaphore(_ANALYSIS_MAX_CONCURRENT)


def _analysis_busy_response():
    """Beta 137 (500#363): 503 tratável do teto global de análises."""
    response = jsonify({
        "error": "Muitas análises em andamento. Tente de novo em instantes.",
        "error_code": "analysis_busy",
    })
    response.status_code = 503
    response.headers['Retry-After'] = str(
        _ANALYSIS_BUSY_RETRY_AFTER_SECONDS)
    return response


def _acquire_analysis_lock(game_id: str, timeout: float = GAME_ANALYSIS_LOCK_TIMEOUT_SECONDS):
    """Beta 107 (300#59): a trava de análise tinha espera infinita — N
    pedidos da mesma partida enfileiravam sem prazo e o gunicorn matava a
    requisição aos 60 s sem resposta. Agora espera no máximo 50 s (o
    orçamento total da análise é 30 s, então quem esperou quase sempre
    reaproveita o cache ao entrar); se estourar, devolve None e o
    chamador responde 503 para tentar de novo, sem travar a tela."""
    with _analysis_locks_guard:
        entry = _analysis_locks.setdefault(game_id, [threading.Lock(), 0])
        entry[1] += 1
        lock = entry[0]
    if lock.acquire(timeout=timeout):
        return lock
    # Espera estourada: desfaz a referência contada acima, senão o
    # registro ficaria preso para sempre e o próximo cálculo criaria
    # outra trava para a mesma partida.
    with _analysis_locks_guard:
        entry = _analysis_locks.get(game_id)
        if entry is not None and entry[0] is lock:
            entry[1] -= 1
            if entry[1] <= 0:
                del _analysis_locks[game_id]
    return None


def _release_analysis_lock(game_id: str, lock) -> None:
    lock.release()
    with _analysis_locks_guard:
        entry = _analysis_locks.get(game_id)
        if entry is not None and entry[0] is lock:
            entry[1] -= 1
            if entry[1] <= 0:
                del _analysis_locks[game_id]


def _cached_analysis(conn, game_id: str, history_len: int, moves_uci=None):
    """Beta 72: payload de cache corrompido recalcula, não vira 500."""
    cached = conn.execute(
        "SELECT payload FROM game_analysis WHERE CAST(game_id AS TEXT) = ? AND CAST(history_len AS INTEGER) = ?",
        (game_id, history_len)).fetchone()
    if not cached:
        return None
    try:
        payload = json.loads(cached['payload'])
    except (TypeError, ValueError):
        return None
    # Beta 74: JSON válido com formato errado também é cache corrompido.
    # Antes, {"precision_version": N} sozinho era devolvido e quebrava a
    # tela de revisão; agora recalcula em vez de confiar no payload.
    if not isinstance(payload, dict):
        return None
    if payload.get('precision_version') != PRECISION_VERSION:
        return None
    # Beta 137 (500#364): cache de motor/livro antigo (ou sem os
    # campos, gravado antes desta beta) recalcula em vez de servir
    # avaliação de outra versão como se fosse a atual.
    if not analysis_cache_versions_match(payload):
        return None
    moves = payload.get('moves')
    positions = payload.get('positions')
    if not isinstance(moves, list) or len(moves) != history_len:
        return None
    if not isinstance(positions, list) or len(positions) != history_len + 1:
        return None
    if not all(isinstance(item, dict) for item in moves + positions):
        return None
    if not isinstance(payload.get('accuracy'), dict):
        return None
    if not isinstance(payload.get('counts'), dict):
        return None
    if not isinstance(payload.get('categories'), dict):
        return None
    # Beta 75: validação profunda. Cache com categoria inventada,
    # número NaN/fora da escala ou contagem negativa quebrava a tela
    # (barrinha/contadores) mesmo com o formato externo certo; e o
    # histórico exato é conferido por hash, não só pelo tamanho —
    # mesmo tamanho com lances diferentes não reaproveita análise.
    if moves_uci is not None:
        expected_hash = hashlib.sha256(
            '\n'.join(moves_uci).encode('utf-8')).hexdigest()
        if payload.get('history_hash') != expected_hash:
            return None

    def _number(value, low, high):
        return (isinstance(value, (int, float))
                and not isinstance(value, bool)
                and value == value and abs(value) != float('inf')
                and low <= value <= high)

    for item in moves:
        if item.get('category') not in CATEGORIES:
            return None
        # Beta 121: tipos dos campos de exibicao — uci/icon/color_hex
        # corrompidos no cache quebravam a tela de revisao.
        if 'uci' in item and not has_uci_format(item.get('uci') or ''):
            return None
        if item.get('best_uci') is not None and not has_uci_format(item.get('best_uci') or ''):
            return None
        if 'icon' in item and not (isinstance(item['icon'], str) and len(item['icon']) <= GAME_ANALYSIS_ICON_MAX_CHARS):
            return None
        if 'color_hex' in item and not (isinstance(item['color_hex'], str)
                                        and re.fullmatch(r'#[0-9a-fA-F]{6}', item['color_hex'])):
            return None
        if not _number(item.get('accuracy'), 0, GAME_ANALYSIS_IMPORT_PERCENT_MAX):
            return None
        # Beta 144 (300#201): cache novo traz expected_best/
        # expected_played; cache antigo, win_before/win_after.
        # Aceita qualquer um dos pares (o cliente normaliza).
        if not _number(item.get('expected_best', item.get('win_before')), 0, GAME_ANALYSIS_IMPORT_PERCENT_MAX):
            return None
        if not _number(item.get('expected_played', item.get('win_after')), 0, GAME_ANALYSIS_IMPORT_PERCENT_MAX):
            return None
    for item in positions:
        if not _number(item.get('win_white'), 0, GAME_ANALYSIS_IMPORT_PERCENT_MAX):
            return None
        if not _number(item.get('cp'), -GAME_ANALYSIS_IMPORT_CP_BOUND, GAME_ANALYSIS_IMPORT_CP_BOUND):
            return None
        mate = item.get('mate')
        if mate is not None and not (
                isinstance(mate, int) and not isinstance(mate, bool)
                and abs(mate) <= GAME_ANALYSIS_IMPORT_MATE_BOUND):
            return None
    # Beta 121: categories com icon/color de tipo errado tambem recalcula.
    for _cat in payload['categories'].values():
        if isinstance(_cat, dict):
            if 'icon' in _cat and not (isinstance(_cat['icon'], str) and len(_cat['icon']) <= GAME_ANALYSIS_ICON_MAX_CHARS):
                return None
            for _key in ('color', 'color_hex'):
                if _key in _cat and not (isinstance(_cat[_key], str)
                                         and re.fullmatch(r'#[0-9a-fA-F]{6}', _cat[_key])):
                    return None
    # Beta 129 (500#189): chaves exatas e soma das contagens por lado
    # = lances daquele lado; cache que nao fecha recalcula.
    if set(payload['counts']) != {'white', 'black'} or \
            set(payload['accuracy']) != {'white', 'black'} or \
            set(payload['categories']) - set(CATEGORIES):
        return None
    for _side, _expected in (('white', (history_len + 1) // 2),
                             ('black', history_len // 2)):
        _sc = payload['counts'][_side]
        if not isinstance(_sc, dict) or set(_sc) - set(CATEGORIES):
            return None
        if sum(v for v in _sc.values()
               if isinstance(v, int) and not isinstance(v, bool)) != _expected:
            return None
    for value in payload['accuracy'].values():
        if value is not None and not _number(value, 0, GAME_ANALYSIS_IMPORT_PERCENT_MAX):
            return None
    for side_counts in payload['counts'].values():
        if not isinstance(side_counts, dict):
            return None
        for category, count in side_counts.items():
            if category not in CATEGORIES:
                return None
            if not (isinstance(count, int)
                    and not isinstance(count, bool) and count >= 0):
                return None
    return payload


def _near_active_valuable(conn, board) -> bool:
    """Beta 138 (500#102/#103): posicao a 1 lance de partida ativa
    que vale algo (sucessora ou antecessora), de qualquer conta.

    Usado no restore: conta alternativa restaurava a posicao da
    partida online (ou um lance a frente) e o bot respondia como
    oraculo. Varredura limitada: acima de 300 partidas ativas que
    valem algo, fail-closed (restore e raro, 6/min). FEN ativo
    ilegivel e ignorado aqui — o caminho exato do _analysis_blocked
    ja e fail-closed no mesmo prefixo.
    """
    # Beta 139 (500#103): posicao inicial e publica — sem esta guarda,
    # qualquer partida ativa apos 1.e4 bloqueava analisar o inicio.
    if board.board_fen() == chess.Board().board_fen():
        return False
    rows = conn.execute(
        "SELECT fen FROM games WHERE CAST(status AS TEXT) = 'active' "
        "AND (CAST(game_type AS TEXT) = 'pvp' "
        "     OR COALESCE(CAST(rated AS INTEGER), 0) != 0 "
        "     OR COALESCE(CAST(classic_mode AS TEXT), '') != '') "
        "LIMIT 301").fetchall()
    if len(rows) > GAME_ANALYSIS_ACTIVE_SCAN_MAX:
        return True
    target = board.board_fen()
    target_pieces = sum(ch.isalpha() for ch in target)
    successors = set()
    for move in list(board.legal_moves):  # list(): push/pop na iteracao
        board.push(move)
        successors.add(board.board_fen())
        board.pop()
    for row in rows:
        try:
            active = chess.Board(_as_text(row['fen']))
        except (ValueError, TypeError, AssertionError):
            continue
        active_fen = active.board_fen()
        if active_fen == target or active_fen in successors:
            return True
        if abs(sum(ch.isalpha() for ch in active_fen) - target_pieces) > 1:
            continue
        for move in list(active.legal_moves):  # idem
            active.push(move)
            reached = active.board_fen() == target
            active.pop()
            if reached:
                return True
    return False


def _analysis_blocked(conn, username, board) -> bool:
    """Recusas anti-oráculo da análise de posição (Betas 72/78/87).

    Bloqueia quando a conta tem partida ativa que vale algo (PvP, ranqueada
    ou clássica/Bermuda), ou quando tabuleiro + vez batem com qualquer
    partida ativa que vale algo — mesmo de outra conta. A posição inicial é
    conhecimento público e não bloqueia ninguém.
    """
    blocking = conn.execute(
        "SELECT 1 FROM games WHERE CAST(status AS TEXT) = 'active' "
        "AND (CAST(white_user AS TEXT) = ? OR CAST(black_user AS TEXT) = ?) "
        # Beta 93: CAST — rated em BLOB '0' comparava != 0 como verdade no
        # SQLite e super-bloqueava partida amigável de treino com 409.
        "AND (CAST(game_type AS TEXT) = 'pvp' OR COALESCE(CAST(rated AS INTEGER), 0) != 0 "
        "     OR COALESCE(CAST(classic_mode AS TEXT), '') != '') LIMIT 1",
        (username, username)).fetchone()
    if blocking:
        return True
    if board.board_fen() == chess.Board().board_fen():
        return False
    # Beta 87 (A5): o LIMIT 200 deixava passar partida ativa fora
    # das 200 mais recentes (conta alternativa recebia a análise).
    # Busca dirigida no banco pelo prefixo do tabuleiro (substr,
    # não LIKE — LIKE é case-insensitive e confundiria peças).
    board_fen_text = board.board_fen()
    active_fens = conn.execute(
        "SELECT fen FROM games WHERE CAST(status AS TEXT) = 'active' "
        "AND (CAST(game_type AS TEXT) = 'pvp' OR COALESCE(CAST(rated AS INTEGER), 0) != 0 "
        "     OR COALESCE(CAST(classic_mode AS TEXT), '') != '') "
        # Beta 136 (500#197): prefixo fixo de 32 casa o indice de
        # expressao; board_fen completo conferido em Python abaixo.
        "AND substr(CAST(fen AS TEXT), 1, 32) = ?",
        (board_fen_text[:GAME_FEN_PREFIX_CHARS],)  # Beta 205 (300#100)
    ).fetchall()
    for active_row in active_fens:
        try:
            active_board = chess.Board(_as_text(active_row['fen']))  # Beta 100
        except (ValueError, TypeError, AssertionError):
            # Beta 121: FEN ativo invalido com o mesmo tabuleiro e
            # fail-closed (nao da para provar que nao e a partida).
            return True
        # Beta 121: mesmo tabuleiro com a vez virada tambem bloqueia
        # (a posicao e a mesma; so muda quem move).
        if active_board.board_fen() == board.board_fen():
            return True
    return False


@game_bp.route('/analysis/position', methods=['POST'])
# Beta 75: 30/min basta para explorar a revisão e não monopoliza os
# 2 slots do motor (cada chamada segura um slot por até ~1 s).
@rate_limit(max_requests=GAME_ANALYSIS_POSITION_RATE_LIMIT, window_seconds=GAME_RATE_WINDOW_SECONDS)
def analysis_position():
    """Avalia uma posicao avulsa (FEN) com o motor. Acesso: logado; bloqueado durante partida ativa
    que vale rating/titulo.
    """
    username = session.get('username')
    if not username:
        return jsonify({"error": "Entre na sua conta para continuar."}), 401
    data = _json_dict(request.get_json(silent=True))  # Beta 95: corpo não-objeto não é 500
    fen = _text_field(data.get('fen') or '')
    if not has_valid_fen(fen):
        return jsonify({"error": "Posição inválida."}), 400
    # Beta 72: oráculo fechado durante partida que vale algo — com
    # partida ativa PvP (dois humanos), ranqueada ou clássica/Bermuda,
    # analisar posição arbitrária é trapaça. Treino contra bot não
    # ranqueado continua permitido.
    try:
        board = chess.Board(fen)
    except (ValueError, AssertionError):
        return jsonify({"error": "Posição inválida."}), 400
    with get_db() as conn:
        # Torneio contra bots: analise de posicao durante a partida do
        # torneio e oraculo (a trava generica ja cobre rated/classica;
        # esta cobre tambem linha corrompida sem essas marcas).
        if conn.execute(
                "SELECT 1 FROM bot_tournament_fixtures f "
                "JOIN bot_tournaments t ON t.id = f.tournament_id "
                "JOIN games g ON CAST(g.id AS TEXT) = CAST(f.game_id AS TEXT) "
                "WHERE CAST(t.owner AS TEXT) = ? "
                "AND CAST(t.status AS TEXT) IN ('ativo', 'partida_em_andamento') "
                "AND CAST(g.status AS TEXT) = 'active' LIMIT 1",
                (username,)).fetchone():
            return jsonify({"error": "Análise indisponível durante partida de torneio."}), 409
        # Beta 139 (500#103): sucessora/antecessora de partida ativa
        # que vale algo tambem e oraculo (antes so a exata bloqueava
        # na analise; o restore ja fechava a vizinha na Beta 138).
        if _analysis_blocked(conn, username, board) or \
                _near_active_valuable(conn, board):
            return jsonify({"error": "Análise de posição indisponível durante partida ativa online, ranqueada ou clássica."}), 409
    # Volta do juiz 348 (J1): devolve a conexao antes do calculo
    # (~1 s de motor); a rechecagem TOCTOU e o assisted depois abrem
    # outra e gravam igual.
    release_request_db()
    from core.analysis import analyze_position
    # Beta 137 (500#363): análise de posição também conta no teto
    # global (disputa o mesmo motor); sem vaga, 503 + Retry-After
    # em vez de enfileirar atrás de análises de partida inteira.
    if not _analysis_semaphore.acquire(blocking=False):
        return _analysis_busy_response()
    try:
        # Beta 289 (500#204): orcamento global do motor (todas as
        # contas), depois da vaga: 503 de semaforo nao gasta orcamento.
        _budget_error = _engine_global_budget_response(
            GAME_ENGINE_BUDGET_COST_POSITION)
        if _budget_error:
            return _budget_error
        result = analyze_position(board)
    except Exception:
        return jsonify({"error": "O motor de xadrez está temporariamente indisponível."}), 503
    finally:
        _analysis_semaphore.release()
    # Beta 105 (MELHORIAS_300 #18): TOCTOU — as recusas acima rodavam só
    # ANTES do cálculo; partida ranqueada criada DURANTE a análise (até
    # ~1 s de motor) recebia o resultado mesmo assim. Recheca com conexão
    # nova antes de entregar; se bloquear agora, 409 sem o resultado.
    with get_db() as conn:
        if _analysis_blocked(conn, username, board) or \
                _near_active_valuable(conn, board):
            return jsonify({"error": "Análise de posição indisponível durante partida ativa online, ranqueada ou clássica."}), 409
    # Beta 99: assisted só depois das recusas anti-oráculo e do sucesso —
    # antes, análise bloqueada (409) já penalizava selo/missões do treino.
    with get_db() as conn:
        conn.execute("UPDATE games SET assisted = 1 WHERE CAST(status AS TEXT) = 'active' AND CAST(game_type AS TEXT) = 'bot' AND (CAST(white_user AS TEXT) = ? OR CAST(black_user AS TEXT) = ?)", (username, username))
    return jsonify({"success": True, "position": result})


@game_bp.route('/game/<game_id>/analysis', methods=['POST'])
@rate_limit(max_requests=GAME_ANALYSIS_RATE_LIMIT, window_seconds=GAME_RATE_WINDOW_SECONDS)
def game_analysis(game_id):
    """Avaliação da partida com Stockfish: precisão, barrinha e classificação por lance. Acesso: logado e partida encerrada; cache aberto a qualquer logado, calculo novo so de um dos jogadores."""
    viewer = session.get('username')
    if not viewer:
        return jsonify({"error": "Entre na sua conta para avaliar partidas."}), 401
    with get_db() as conn:
        game = conn.execute(
            "SELECT white_user, black_user, history, status FROM games WHERE CAST(id AS TEXT) = ?", (game_id,)
        ).fetchone()
        if not game:
            return jsonify({"error": "Partida não encontrada."}), 404
        if _as_text(game['status']) not in FINISHED_STATUSES:  # Beta 115 fail-closed
            return jsonify({"error": "A partida ainda está em andamento."}), 409
        _is_participant = viewer in (_as_text(game['white_user']), _as_text(game['black_user']))
        # Beta 159 (500#142): analisar segue o espectador livre na
        # LEITURA do cache; disparar o calculo caro continua so dos
        # jogadores (500#150, guarda logo abaixo).
        # Beta 121: JSON lixo/nao-lista tambem e 422 (antes virava
        # 'sem lances' 400); sequencia ilegal idem, sem gastar motor.
        if _history_is_corrupt(game['history']):
            return jsonify({"error": "O registro desta partida está incompleto."}), 422
        history = _normalize_history(game['history'])
        moves_uci = [str(item.get('uci', '')).strip().lower() for item in history]  # Beta 132 (500#365): caixa unica p/ cache/hash/motor
        # Beta 72: uci corrompido é registro incompleto (422), não 503/500.
        if any(not has_uci_format(move) for move in moves_uci):
            return jsonify({"error": "O registro desta partida está incompleto."}), 422
        if not moves_uci:
            return jsonify({"error": "Partida sem lances para avaliar."}), 400
        # Beta 131 (500#188): teto alinhado ao analyze_game (1000
        # meios-lances, com orçamento total próprio) — 240 recusava
        # partida longa legítima que o motor avalia.
        if len(moves_uci) > GAME_ANALYSIS_MAX_PLIES:
            return jsonify({"error": "Partida longa demais para avaliar de uma vez."}), 400
        # Beta 121: legalidade conferida depois dos tetos (sem varrer
        # historico gigante) e antes de cache/motor.
        _check_board = chess.Board()
        try:
            for _uci in moves_uci:
                _mv = chess.Move.from_uci(_uci.lower())  # Beta 129: UCI maiusculo legado
                if not _check_board.is_legal(_mv):
                    raise ValueError('ilegal')
                _check_board.push(_mv)
        except (ValueError, TypeError, AssertionError):
            return jsonify({"error": "O registro desta partida está incompleto."}), 422
        payload = _cached_analysis(conn, game_id, len(moves_uci), moves_uci)
        if payload is not None:
            return jsonify({"success": True, "cached": True, "analysis": payload})
        # Beta 138 (500#150): amigo espectador le o cache, mas nao
        # dispara o calculo caro nem grava cache na partida alheia;
        # quem calcula e um dos jogadores. Sem cache, 409 claro.
        if not _is_participant:
            return jsonify({"error": "A avaliação desta partida ainda não foi calculada por um dos jogadores."}), 409
    # Beta 72: um cálculo por partida de cada vez; quem esperou na trava
    # reconfere o cache ao entrar e reaproveita o resultado. Nenhuma
    # transação de escrita do banco fica aberta durante o cálculo.
    # Beta 107 (300#59): espera com prazo — sem vaga em 50 s, 503 para
    # tentar de novo em vez de travar até o gunicorn matar a requisição.
    # Volta do juiz 348 (J1): com a conexao unica, sair do contexto
    # de leitura nao devolvia mais a conexao -- quem esperava a trava
    # (ate 50 s) e quem calculava (ate ~30 s) segurava vaga do pool
    # e transacao de leitura aberta. Devolve antes da espera; a
    # reconferencia do cache e a gravacao dele abrem outra.
    release_request_db()
    _lock_wait_started = time.monotonic()
    lock = _acquire_analysis_lock(game_id)
    _lock_waited = time.monotonic() - _lock_wait_started
    if lock is None:
        return jsonify({"error": "A análise desta partida já está em andamento. Tente de novo em instantes."}), 503
    semaphore_acquired = False
    try:
        # Beta 137 (500#168): reconferência do cache DENTRO da trava
        # (já existia; mantida e agora também antes do semáforo):
        # quem esperou o cálculo alheio reaproveita o resultado
        # gravado em vez de recalcular e sobrescrever o cache, e
        # acerto de cache não consome vaga do teto global.
        with get_db() as conn:
            payload = _cached_analysis(conn, game_id, len(moves_uci), moves_uci)
        if payload is not None:
            return jsonify({"success": True, "cached": True, "analysis": payload})
        # Ciclo 2: esperou >=12 s na trava e nao ha cache: nao computar
        # agora (espera + orcamento estouraria o timeout do worker);
        # 503 tratavel e o retry pega cache ou parede cheia.
        if _lock_waited >= 12.0:
            return _analysis_busy_response()
        # Beta 137 (500#363): teto global não-bloqueante — sem vaga,
        # 503 + Retry-After imediato (a trava da partida é liberada
        # no finally, então a próxima tentativa não fica presa).
        if not _analysis_semaphore.acquire(blocking=False):
            return _analysis_busy_response()
        semaphore_acquired = True
        # Beta 289 (500#204): orcamento global so p/ calculo novo
        # (cache acima nao pagou nada; 503 de semaforo idem). O
        # finally libera o semaforo tambem neste retorno.
        _budget_error = _engine_global_budget_response(
            GAME_ENGINE_BUDGET_COST_ANALYSIS)
        if _budget_error:
            return _budget_error
        from core.analysis import analyze_game
        # Volta do juiz 348 (J1): a reconferencia do cache dentro da
        # trava reabriu a conexao da requisicao; devolve de novo
        # antes do calculo, senao quem calcula segura a vaga os
        # ~30 s. A gravacao do cache abaixo abre outra.
        release_request_db()
        # Beta 348 (QA-A3): sem cancelamento -- desde a 347 sair da
        # revisao/navegador nao cancela o calculo (ele termina e
        # grava o cache); a rota /analysis/cancel e o evento sairam.
        try:
            analysis = analyze_game(moves_uci)
        except Exception:
            return jsonify({"error": "O Stockfish não conseguiu avaliar esta partida agora. Tente de novo."}), 503
        with get_db() as conn:
            # Beta 119: linha antiga com game_id em BLOB nao casa a PK do
            # upsert e o fetchone seguia pegando o payload velho (hash
            # nunca bate): Stockfish recalculava para sempre. Normaliza
            # apagando qualquer linha da partida antes de gravar a nova,
            # sob a mesma trava de analise (sem corrida de escrita).
            conn.execute("DELETE FROM game_analysis WHERE CAST(game_id AS TEXT) = ?", (game_id,))
            conn.execute(
                "INSERT INTO game_analysis (game_id, history_len, payload) VALUES (?, ?, ?) "
                "ON CONFLICT(game_id) DO UPDATE SET history_len = excluded.history_len, payload = excluded.payload",
                (game_id, len(moves_uci), json.dumps(analysis)))
        return jsonify({"success": True, "cached": False, "analysis": analysis})
    finally:
        if semaphore_acquired:
            _analysis_semaphore.release()
        _release_analysis_lock(game_id, lock)


CHAT_MAX_LENGTH = 200
CHAT_MAX_MESSAGES = 300


def _strip_unsafe_chat_chars(text: str) -> str:
    """Beta 138 (500#147, parcial): remove Cf/bidi/zero-width.

    A regex antiga cobria so parte (faltavam isolados U+2066-2069,
    U+061C, soft hyphen e demais Cf). ZWJ entre caracteres visiveis
    fica (emoji composto); solto sai. Block (Beta 147) e mute
    (Beta 148) filtram a leitura do chat no GET abaixo.
    """
    out = []
    for i, ch in enumerate(text or ''):
        if ch == '\u200d':
            if 0 < i < len(text) - 1 and not text[i - 1].isspace() \
                    and not text[i + 1].isspace():
                out.append(ch)
            continue
        if unicodedata.category(ch) == 'Cf' or ord(ch) in (0x034f, 0x180e):
            continue
        out.append(ch)
    return ''.join(out)


def _chat_participant(conn, game_id, username):
    """Devolve (partida, erro): só os dois jogadores de uma partida entre jogadores usam o chat."""
    game = conn.execute(
        "SELECT white_user, black_user, creator_user, status, game_type FROM games WHERE CAST(id AS TEXT) = ?",
        (game_id,)).fetchone()
    if not game:
        return None, (jsonify({"error": "Partida não encontrada."}), 404)
    if _as_text(game['game_type']) != 'pvp':  # game_type em BLOB casa
        return None, (jsonify({"error": "O chat existe só em partidas entre jogadores."}), 400)
    # Beta 72: criador do desafio 'waiting' também é participante do chat.
    if username not in (_as_text(game['white_user']), _as_text(game['black_user'])) and not (
            _as_text(game['status']) == 'waiting' and username == _as_text(game['creator_user'])):  # Beta 102
        return None, (jsonify({"error": "Só os jogadores da partida podem usar o chat."}), 403)
    return game, None


@game_bp.route('/game/<game_id>/chat', methods=['GET'])
@rate_limit(max_requests=GAME_CHAT_LIST_RATE_LIMIT, window_seconds=GAME_RATE_WINDOW_SECONDS)
def game_chat_list(game_id):
    """Mensagens do chat da partida apos o id informado. Acesso: logado participante do PvP
    (criador aguardando incluido); bloqueio e mute filtram a leitura.
    """
    username = session.get('username')
    if not username:
        return jsonify({"error": "Entre na sua conta para usar o chat."}), 401
    after = parse_bounded_integer(request.args.get('after', 0), 0, GAME_CHAT_AFTER_MAX)
    if after is None:
        return jsonify({"error": "Posição do chat inválida."}), 400
    with get_db() as conn:
        game, error = _chat_participant(conn, game_id, username)
        if error:
            return error
        rows = conn.execute(
            # Beta 120: id em BLOB não casava o filtro/ordem e derrubava
            # o jsonify; CAST no SQL e _safe_int no payload abaixo.
            # Beta 128 (500#148): busca 101 p/ saber se há mais sem
            # COUNT extra; cliente pagina na hora em vez de esperar
            # o próximo poll de 6 s por lote de backlog.
            # Beta 147 (500#147): quem bloqueou nao ve as mensagens do
            # bloqueado. Beta 148 (500#147): idem p/ quem silenciou
            # (mute, sem desfazer amizade/DM). Filtros no SQL p/
            # has_more/next_after seguirem exatos; CAST casa linha
            # legada/corrompida em BLOB dos dois lados.
            # Beta 329 (latencia): o nome atual do remetente vem na
            # propria SELECT como subconsulta escalar com LIMIT 1
            # (mesmo padrao da Beta 322) — era um player_identities
            # separado por poll de 6 s em toda partida PvP. Sem linha
            # em users (conta apagada) a subconsulta devolve NULL e o
            # payload cai p/ o username, igual ao fallback de sempre.
            "SELECT id, sender, message, created_at, "
            "(SELECT display_name FROM users WHERE CAST(username AS TEXT) = CAST(game_chat.sender AS TEXT) LIMIT 1) AS sender_name, "
            # Beta 358 (juiz 2): nome colorido do remetente, na
            # mesma SELECT (sem consulta extra no poll).
            "(SELECT active_name_effect FROM users WHERE CAST(username AS TEXT) = CAST(game_chat.sender AS TEXT) LIMIT 1) AS sender_name_effect "
            "FROM game_chat WHERE CAST(game_id AS TEXT) = ? AND CAST(id AS INTEGER) > ? "
            "AND COALESCE(CAST(moderation_state AS TEXT), '') = '' "
            "AND NOT EXISTS (SELECT 1 FROM user_blocks WHERE CAST(blocker AS TEXT) = CAST(? AS TEXT) "
            "AND CAST(blocked AS TEXT) = CAST(game_chat.sender AS TEXT)) "
            "AND NOT EXISTS (SELECT 1 FROM user_mutes WHERE CAST(muter AS TEXT) = CAST(? AS TEXT) "
            "AND CAST(muted AS TEXT) = CAST(game_chat.sender AS TEXT)) "
            "ORDER BY CAST(id AS INTEGER) ASC LIMIT 101",
            (game_id, after, username, username)
        ).fetchall()
        # Beta 311 (latencia): o poll do chat (6 s) abria um segundo
        # get_db so p/ resolver as identidades dos remetentes. A
        # leitura e somente-leitura e a pagina ja esta fatiada aqui:
        # resolve na mesma conexao/transacao (1 contexto a menos por
        # poll; no Postgres e um round-trip Render<->Neon a menos).
        # Beta 329 (latencia): a leitura separada de identidades saiu
        # de vez — o nome do remetente ja vem na SELECT acima.
        has_more = len(rows) > GAME_CHAT_PAGE_SIZE
        rows = rows[:GAME_CHAT_PAGE_SIZE]
    messages = [
        {"id": _safe_int(row['id'], 0), "sender": _as_text(row['sender']),
         "sender_display_name": _as_text(row['sender_name']) or _as_text(row['sender']),  # Beta 294/329: nome atual, fallback p/ username
         "sender_name_effect": _as_text(row['sender_name_effect']) if _as_text(row['sender_name_effect']) in NAME_EFFECT_ITEMS else "",  # Beta 358 juiz 2: so id conhecido
         "message": _strip_unsafe_chat_chars(_as_text(row['message'])), "created_at": _as_text(row['created_at'])}  # Beta 94/120; Beta 138: legado bidi nao volta
        for row in rows
    ]
    return jsonify({"messages": messages, "has_more": has_more,
                    "next_after": messages[-1]["id"] if messages else after})


@game_bp.route('/game/<game_id>/chat', methods=['POST'])
@rate_limit(max_requests=GAME_CHAT_SEND_RATE_LIMIT, window_seconds=GAME_RATE_WINDOW_SECONDS)
def game_chat_send(game_id):
    """Envia mensagem ao chat da partida. Acesso: logado participante do PvP (criador aguardando
    incluido).
    """
    username = session.get('username')
    if not username:
        return jsonify({"error": "Entre na sua conta para usar o chat."}), 401
    data = _json_dict(request.get_json(silent=True))  # Beta 95: corpo não-objeto não é 500
    _sticker_req = 'sticker' in data
    if _sticker_req and data.get('message'):
        return jsonify({"error": "Adesivo inválido."}), 400
    if not _sticker_req and not isinstance(data.get('message'), str):
        return jsonify({"error": "Mensagem inválida."}), 400
    message = _text_field(data.get('message'))  # Beta 99: surrogate não vira 500 no INSERT
    # Beta 121: zero-width/bidi nao sao mensagem (passavam como texto
    # invisivel); remove antes de conferir se sobrou algo.
    message = _strip_unsafe_chat_chars(message)  # Beta 138 (500#147)
    message = re.sub(r'[\x00-\x1f\x7f\s]+', ' ', message).strip()  # sem caracteres de controle nem espaços repetidos
    if is_reserved_sticker_text(message):
        return jsonify({"error": "Mensagem inválida."}), 400
    if not message and not _sticker_req:
        return jsonify({"error": "Escreva uma mensagem."}), 400
    if len(message) > CHAT_MAX_LENGTH:
        return jsonify({"error": f"A mensagem deve ter no máximo {CHAT_MAX_LENGTH} caracteres."}), 400
    with get_db() as conn:
        begin_scoped_transaction(conn, f"game:{game_id}")
        game, error = _chat_participant(conn, game_id, username)
        if error:
            return error
        if _mod_restriction(conn, username, ('chat',)):
            return jsonify({"error": _mod_restriction_error(None),
                            "error_code": "moderation_restricted"}), 403
        # Beta 130 (500#146): enviar so com a partida ativa ou encerrada
        # de verdade (o "gg" pos-jogo entre os dois jogadores continua).
        # Abortada vira historico somente-leitura (GET segue liberado) e
        # desafio 'waiting' ainda nao tem oponente para conversar; antes
        # os dois aceitavam mensagem nova.
        # Beta 131: status encerrado real (resigned/checkmate/...), nao
        # o literal 'finished' da Beta 130, que bloqueava o gg.
        if _as_text(game['status']) != 'active' and _as_text(game['status']) not in (FINISHED_STATUSES - {'aborted'}):
            return jsonify({"error": "O chat só aceita mensagens durante a partida."}), 400
        if _sticker_req:
            message, _sticker_err = resolve_sticker(conn, username, data)
            if _sticker_err:
                return jsonify({"error": _sticker_err[0]}), _sticker_err[1]
        # Beta 313 (latencia): o teto de mensagens era conferido num
        # COUNT separado e o INSERT vinha depois — 2 round-trips no
        # caminho de sucesso de cada mensagem. Agora o INSERT guarda
        # o teto na propria instrucao (subconsulta escalar com o
        # mesmo predicado CAST): grava 1 linha se ainda cabe, 0 se
        # estourou, e o rowcount distingue os dois sem segunda
        # consulta. A trava de escopo da partida (acima) segue
        # serializando os envios, como antes.
        inserted = conn.execute(
            "INSERT INTO game_chat (game_id, sender, message) "
            "SELECT ?, ?, ? WHERE (SELECT COUNT(*) FROM game_chat WHERE CAST(game_id AS TEXT) = ?) < ?",
            (game_id, username, message, game_id, CHAT_MAX_MESSAGES))
        if inserted.rowcount != 1:
            return jsonify({"error": "O chat desta partida atingiu o limite de mensagens."}), 400
    return jsonify({"success": True})


def _clocks_after_history(history, time_initial, current_white=None, current_black=None, time_increment=0):
    # Beta 72: histórico/time_initial corrompidos não viram 500 aqui.
    items = _normalize_history(history)
    for item in reversed(items):
        if isinstance(item.get('white_time'), (int, float)) and isinstance(item.get('black_time'), (int, float)):
            # Beta 119: teto fisico por lado (inicial + incremento x
            # lances do lado). Historico corrompido com 86400 num 180+2
            # ressuscitava relogio de 24h no takeback; o teto da Beta 118
            # so valia para a linha, nao para o historico. Sem relogio
            # (inicial 0) mantem o valor saneado, sem teto inventado.
            # Beta 121: ritmo clampado tambem aqui (negativo/gigante
            # corrompido nao vira teto inventado no takeback).
            initial = float(_clamp_time_initial(time_initial))
            increment = float(_clamp_time_increment(time_increment))
            def _cap(value, plies):
                value = _safe_float(value, 0)
                if initial <= 0:
                    return max(0.0, value)
                return max(0.0, min(value, initial + increment * max(1, plies)))
            white_plies = (len(items) + 1) // 2
            black_plies = max(1, len(items) // 2)
            return _cap(item['white_time'], white_plies), _cap(item['black_time'], black_plies)
    # Beta 115: histórico sem tempos gravados (legado/restaurado) não
    # devolve o relógio cheio no takeback — mantém os relógios atuais
    # da linha (teto: o inicial, contra linha corrompida inflada).
    cap = float(_clamp_time_initial(time_initial))  # Beta 121: clamp
    def _keep(current):
        value = _safe_float(current, cap)
        return max(0.0, min(value, cap)) if cap > 0 else max(0.0, value)
    return _keep(current_white), _keep(current_black)


def _cap_takeback_clocks(row, white_time, black_time):
    # Beta 129 (500#112): restaurar snapshot nao apaga o tempo pensado
    # na vez atual — teto e o relogio efetivo de agora (gravado menos
    # decorrido do lado a mover). Sem isso, pensar 60s e voltar lance
    # repetia sem a bandeira cair nunca.
    try:
        elapsed = max(0.0, time.time() - _epoch_seconds(row['last_move_time'], time.time()))
    except Exception:
        elapsed = 0.0
    turn = _effective_turn(row)
    eff_w = _capped_clock(row['white_time'], 0) - (elapsed if turn == 'w' else 0.0)
    eff_b = _capped_clock(row['black_time'], 0) - (elapsed if turn == 'b' else 0.0)
    return (min(white_time, max(GAME_CLOCK_FLOOR_SECONDS, eff_w)),
            min(black_time, max(GAME_CLOCK_FLOOR_SECONDS, eff_b)))


@game_bp.route('/game/<game_id>/takeback', methods=['POST'])
@rate_limit(max_requests=GAME_TAKEBACK_RATE_LIMIT, window_seconds=GAME_RATE_WINDOW_SECONDS)
def game_takeback(game_id):
    """Pede, aceita ou recusa voltar um lance. Acesso: participante da partida; nao vale em
    ranqueada/classica.
    """
    data = _json_dict(request.get_json(silent=True))  # Beta 95: corpo não-objeto não é 500
    action = _text_field(data.get('action', 'request')).strip().lower()

    with get_db() as conn:
        begin_scoped_transaction(conn, f"game:{game_id}")
        username = resolve_game_actor(conn, game_id)  # Beta 135 (500#154)
        if not username:
            return jsonify({"error": "Autenticação necessária para alterar uma partida de conta registrada."}), 401
        row = conn.execute(f"SELECT {_GAME_ROW_COLUMNS} FROM games WHERE CAST(id AS TEXT) = ?", (game_id,)).fetchone()
        if not row:
            return jsonify({"error": "Partida não encontrada."}), 404

        white_user = _as_text(row['white_user'])  # Beta 101: BLOB não casava o participante
        black_user = _as_text(row['black_user'])
        status = _as_text(row['status'])  # Beta 102: status em BLOB não casava 'active'/'waiting'
        game_type = _as_text(row['game_type'])  # Beta 100
        history = _normalize_history(row['history'])
        requested_by = _as_text(row['takeback_requested_by'])  # Beta 168 (300#51): coluna garantida

        if status != 'active':
            return jsonify({"error": "Partida não está ativa."}), 400
        if username not in (white_user, black_user):
            return jsonify({"error": "Você não é participante desta partida."}), 403
        # Beta 121: game_type desconhecido nao cai no ramo PvP de takeback.
        if game_type not in ('pvp', 'bot'):
            return jsonify({"error": "Registro da partida inconsistente; recarregue a página."}), 409
        # Beta 72: bandeira do lado da vez liquida timeout antes do takeback.
        expired_response = _settle_expired_clock(conn, game_id, row, username)
        if expired_response:
            return expired_response

        # Torneio (bots ou online): voltar lance desligado (ajuda nao
        # pode decidir classificacao nem premio, nem queimar
        # selo/rating).
        if is_active_tournament_game(conn, game_id) or \
                is_active_online_tournament_game(conn, game_id):
            return jsonify({"error": "Voltar lance não é permitido em partida de torneio."}), 403

        # --- Contra bot: desfaz na hora (2 lances: o do bot e o seu) ---
        if game_type == 'bot':
            # Beta 95: cancel/decline contra bot não desfazem lance algum
            # (antes qualquer action desfazia o par, como o empate da B53).
            if action in ('cancel', 'decline'):
                return jsonify({"success": True, "message": "Pedido cancelado."})
            if action != 'request':
                return jsonify({"error": "Ação inválida."}), 400
            if len(history) < 2:
                return jsonify({"error": "Não há lances suficientes para voltar."}), 400
            # Beta 87 (A3): com a vez do bot (ele ainda pensando ou lance
            # pendente de um 503), desfazer 2 lances removia o lance do
            # jogador E o anterior do bot e devolvia a vez ao bot. Só
            # desfaz o par quando a vez é do jogador.
            player_turn = 'w' if username == white_user else 'b'
            if _effective_turn(row) != player_turn:  # Beta 100: BLOB decidia a vez errada
                return jsonify({"error": "Aguarde o lance do bot para voltar lances."}), 409

            history.pop()
            history.pop()

            # Beta 52: reconstruir com lance ilegal (histórico corrompido)
            # respondia 500; agora é erro tratável e nada é gravado.
            # push() não valida legalidade: conferir antes, como em
            # board_from_game_state.
            new_board = chess.Board()
            try:
                for item in history:
                    move = chess.Move.from_uci(item['uci'])
                    if not new_board.is_legal(move):
                        raise ValueError('Histórico contém lance ilegal.')
                    new_board.push(move)
            except (ValueError, KeyError, TypeError):
                return jsonify({"error": "Registro da partida inconsistente; não é possível voltar lances."}), 400

            # Beta 72: takeback contra bot em partida clássica/Bermuda ou
            # ranqueada anulava a liquidação (voltava o lance e marcava
            # assisted, zerando rating/moedas do fim). Só treino volta.
            # (Depois da validação do histórico: registro podre segue 400.)
            if _as_text(row['classic_mode']) or _safe_int(row['rated'], 0):  # Beta 89: rated texto saneado; Beta 100: classic decodificado
                return jsonify({"error": "Voltar lance não é permitido em partida clássica ou ranqueada."}), 403
            next_turn = 'w' if new_board.turn == chess.WHITE else 'b'
            white_time, black_time = _cap_takeback_clocks(row, *_clocks_after_history(history, row['time_initial'], row['white_time'], row['black_time'], row['time_increment']))  # Beta 129 (500#112)
            # Beta 57: só grava se a partida continua ativa e intocada desde
            # a leitura (o /state pode ter encerrado no meio, no PostgreSQL).
            claimed_takeback = conn.execute("""
                UPDATE games SET fen = ?, history = ?, turn = ?, white_time = ?, black_time = ?,
                                 last_move_time = ?, draw_offered_by = NULL, takeback_requested_by = NULL,
                                 assisted = 1, updated_at = CURRENT_TIMESTAMP
                WHERE CAST(id AS TEXT) = ? AND CAST(status AS TEXT) = 'active' AND COALESCE(last_move_time, -1) = COALESCE(?, -1)
            """, (new_board.fen(), json.dumps(history), next_turn, white_time, black_time,
                  time.time(), game_id, row['last_move_time']))
            if claimed_takeback.rowcount < 1:
                return jsonify({"error": "A partida já encerrou ou mudou; recarregue a página."}), 409

            return jsonify({
                "success": True, "fen": new_board.fen(), "history": history, "turn": next_turn,
                "white_time": white_time, "black_time": black_time, "assisted": True
            })

        # --- Contra humano: precisa da aprovação do adversário ---
        # Beta 96: takeback em rated/Bermuda rebobinava posicao e relogios.
        if _safe_int(row['rated'], 0) or _as_text(row['classic_mode']):
            return jsonify({"error": "Voltar lance não é permitido em partida ranqueada ou clássica."}), 403
        opponent = black_user if username == white_user else white_user
        # Beta 132 (500#186): cor do lance pelo campo turn (historico que
        # comeca de pretas nao troca os donos); paridade so como fallback.
        def _ply_turn(item, index):
            _t = item.get('turn') if isinstance(item, dict) else None
            return _t if _t in ('w', 'b') else ('w' if index % 2 == 0 else 'b')
        my_letter = 'w' if username == white_user else 'b'
        opponent_letter = 'b' if my_letter == 'w' else 'w'
        # Beta 131: entrada sem UCI válido não é lance — filtra ANTES
        # da paridade, senão lixo no histórico troca de quem é cada
        # lance e o aceite truncava no ponto errado (e gravava o lixo).
        history = [item for item in history
                   if isinstance(item, dict) and has_uci_format(item.get('uci') or '')]

        if action == 'request':
            if not any(_ply_turn(item, i) == my_letter for i, item in enumerate(history)):  # Beta 132 (500#186)
                return jsonify({"error": "Você ainda não fez nenhum lance para voltar."}), 400
            if requested_by == opponent:
                return jsonify({"error": "O adversário também pediu para voltar um lance. Responda ao pedido dele."}), 409
            # Beta 65: guarda de status como nos demais fins — o poll /state
            # (sem trava) pode encerrar a partida entre a leitura e esta
            # escrita no PostgreSQL; pedido não pode renascer em partida encerrada.
            # Beta 80: rowcount conferido — sem casar, o pedido não existe e
            # a resposta não pode dizer "Pedido enviado" (mentira de UX).
            sent = conn.execute(
                # Beta 128 (500#158): guarda pelo solicitante observado.
                "UPDATE games SET takeback_requested_by = ?, updated_at = CURRENT_TIMESTAMP WHERE CAST(id AS TEXT) = ? AND CAST(status AS TEXT) = 'active' AND COALESCE(CAST(takeback_requested_by AS TEXT), '') = COALESCE(?, '')",
                (username, game_id, requested_by or None)
            )
            if sent.rowcount < 1:
                return jsonify({"error": "A partida não está mais ativa."}), 409
            return jsonify({"success": True, "pending": True, "message": "Pedido enviado. Aguardando o adversário aceitar."})

        if action == 'cancel':
            if requested_by == username:
                cancelled_tb = conn.execute("UPDATE games SET takeback_requested_by = NULL WHERE CAST(id AS TEXT) = ? AND CAST(status AS TEXT) = 'active' AND CAST(takeback_requested_by AS TEXT) = ?", (game_id, username))  # Beta 128 (500#158)
                if cancelled_tb.rowcount < 1:  # Beta 80: idem — sem casar, nada foi cancelado
                    return jsonify({"error": "A partida não está mais ativa."}), 409
            return jsonify({"success": True, "message": "Pedido cancelado."})

        if action == 'decline':
            if requested_by != opponent:
                return jsonify({"error": "Nenhum pedido pendente do adversário."}), 400
            declined_tb = conn.execute("UPDATE games SET takeback_requested_by = NULL WHERE CAST(id AS TEXT) = ? AND CAST(status AS TEXT) = 'active' AND CAST(takeback_requested_by AS TEXT) = ?", (game_id, opponent))  # Beta 128 (500#158)
            if declined_tb.rowcount < 1:  # Beta 80
                return jsonify({"error": "A partida não está mais ativa."}), 409
            return jsonify({"success": True, "message": "Pedido recusado."})

        if action == 'accept':
            if requested_by != opponent:
                return jsonify({"error": "Nenhum pedido pendente do adversário."}), 400
            requester_plies = [i for i, item in enumerate(history) if _ply_turn(item, i) == opponent_letter]  # Beta 132 (500#186)
            if requester_plies and requester_plies[-1] < len(history) - 2:
                # Beta 128 (500#159): limpeza só do pedido expirado
                # observado, em partida ainda ativa.
                conn.execute("UPDATE games SET takeback_requested_by = NULL WHERE CAST(id AS TEXT) = ? AND CAST(status AS TEXT) = 'active' AND CAST(takeback_requested_by AS TEXT) = ?", (game_id, opponent))
                return jsonify({"error": "O pedido de voltar lance expirou porque a partida continuou."}), 409
            if not requester_plies:
                conn.execute("UPDATE games SET takeback_requested_by = NULL WHERE CAST(id AS TEXT) = ? AND CAST(status AS TEXT) = 'active' AND CAST(takeback_requested_by AS TEXT) = ?", (game_id, opponent))  # Beta 128 (500#159)
                return jsonify({"error": "Não há lance para voltar."}), 400

            history = history[:requester_plies[-1]]
            # Beta 52: mesma proteção do caminho contra bot (nada de 500);
            # push() não valida legalidade, conferir antes de aplicar.
            new_board = chess.Board()
            try:
                for item in history:
                    move = chess.Move.from_uci(item['uci'])
                    if not new_board.is_legal(move):
                        raise ValueError('Histórico contém lance ilegal.')
                    new_board.push(move)
            except (ValueError, KeyError, TypeError):
                return jsonify({"error": "Registro da partida inconsistente; não é possível voltar lances."}), 400
            next_turn = 'w' if new_board.turn == chess.WHITE else 'b'
            white_time, black_time = _cap_takeback_clocks(row, *_clocks_after_history(history, row['time_initial'], row['white_time'], row['black_time'], row['time_increment']))  # Beta 129 (500#112)
            # Beta 57: idem ao takeback contra bot — guarda + rowcount.
            # Beta 117: takeback PvP tambem marca assisted (sem moedas).
            claimed_takeback = conn.execute("""
                UPDATE games SET fen = ?, history = ?, turn = ?, white_time = ?, black_time = ?,
                                 last_move_time = ?, takeback_requested_by = NULL, draw_offered_by = NULL,
                                 assisted = 1, updated_at = CURRENT_TIMESTAMP
                WHERE CAST(id AS TEXT) = ? AND CAST(status AS TEXT) = 'active' AND COALESCE(last_move_time, -1) = COALESCE(?, -1)
                  AND CAST(takeback_requested_by AS TEXT) = ?
            """, (new_board.fen(), json.dumps(history), next_turn, white_time, black_time,
                  time.time(), game_id, row['last_move_time'], opponent))  # Beta 128 (500#158)
            if claimed_takeback.rowcount < 1:
                return jsonify({"error": "A partida já encerrou ou mudou; recarregue a página."}), 409

            return jsonify({
                "success": True, "fen": new_board.fen(), "history": history, "turn": next_turn,
                "white_time": white_time, "black_time": black_time
            })

        return jsonify({"error": "Ação inválida."}), 400

@game_bp.route('/game/<game_id>/claim_timeout', methods=['POST'])
@rate_limit(max_requests=GAME_CLAIM_TIMEOUT_RATE_LIMIT, window_seconds=GAME_RATE_WINDOW_SECONDS)
def game_claim_timeout(game_id):
    """Reivindica vitoria por tempo esgotado do oponente. Acesso: participante da partida (conta ou
    convidado dono contra bot).
    """
    with get_db() as conn:
        begin_scoped_transaction(conn, f"game:{game_id}")
        username = resolve_game_actor(conn, game_id)  # Beta 135 (500#154)
        if not username:
            return jsonify({"error": "Autenticação necessária para reivindicar timeout."}), 401
        row = conn.execute(f"SELECT {_GAME_ROW_COLUMNS} FROM games WHERE CAST(id AS TEXT) = ?", (game_id,)).fetchone()
        if not row:
            return jsonify({"error": "Partida não encontrada."}), 404

        white_user = _as_text(row['white_user'])  # Beta 102: BLOB era recusado como não-participante
        black_user = _as_text(row['black_user'])
        if username not in (white_user, black_user):
            return jsonify({"error": "Somente os participantes podem reivindicar timeout."}), 403
        status = _as_text(row['status'])  # Beta 102: status em BLOB não casava 'active'/'waiting'
        # Beta 72: NULL/corrompido em relógios e ratings não vira 500.
        time_initial = _clamp_time_initial(row['time_initial'])
        white_time = _capped_clock(row['white_time'], 0)  # Beta 121: ativa, texto nao ressuscita
        black_time = _capped_clock(row['black_time'], 0)
        last_move_time = row['last_move_time']
        fen = _as_text(row['fen'])  # Beta 100
        turn = _effective_turn(row)  # Beta 100: inválido cai para a vez do FEN
        rated = _safe_int(row['rated'], 0)  # Beta 89: texto '0' não conta como ranqueada
        game_type = _as_text(row['game_type'])  # Beta 100
        time_increment = _clamp_time_increment(row['time_increment'])
        bot_rating = _safe_int(row['bot_rating'], 0)
        bot_number = _safe_int(row['bot_number'], 0)
        bot_seal = seal_for_game_fields(row['bot_seal'], row['classic_bot_number'], row['classic_mode'])  # Beta 349: idem
        classic_mode = _as_text(row['classic_mode'])  # Beta 100: BLOB perdia a liquidação Bermuda
        classic_bot_number = _safe_int(row['classic_bot_number'], 0)
        history = _normalize_history(row['history'])

        if status == 'timeout':
            return jsonify({"success": True, "status": "timeout", "winner": _as_text(row['winner']),
                            "reason": _as_text(row['termination_reason']) or 'Tempo esgotado!',
                            "missions_completed": [], "rating_change": 0, "new_rating": None,
                            "classic_rating_change": 0, "earned_coins": 0})  # Beta 99 (500#184)
        if status != 'active' or time_initial <= 0:
            return jsonify({"error": "Partida sem relógio ativo."}), 400
        now = time.time()
        # Beta 121: NULL/lixo nao vira 'now' solto (a guarda do UPDATE
        # nunca casaria); o reparo abaixo grava e devolve o instante.
        # Beta 119: claim_timeout tambem repara last_move_time futuro
        # (Beta 118 fez em state/move/settle; aqui a partida ficava
        # travada para quem so reivindica). A guarda dos UPDATEs abaixo
        # usa o valor reparado, nao o futuro cru da linha.
        _repaired = _repair_future_last_move(conn, game_id, last_move_time, now)
        if _repaired is not None:
            last_move_time = _repaired
        elapsed = max(0.0, now - _epoch_seconds(last_move_time, now))  # Beta 72: NULL defensivo; BLOB decodificado
        # Beta 52: timeout só precisa da posição (mate_possible); histórico
        # divergente cai para o FEN em vez de responder 500.
        board = _safe_board(fen, history)
        if board is None:
            return jsonify({"error": "Registro da partida inconsistente; recarregue a página."}), 409
        _claim_bot_flag = _recorded_bot_flag(
            game_type, white_user, black_user,
            white_time, black_time, time_initial)
        if turn is None and not _claim_bot_flag:  # Beta 100: sem vez confiável, não liquida bandeira de ninguém
            return jsonify({"error": "Registro da partida inconsistente; recarregue a página."}), 409
        # Beta 117: terminal liquida pelo tabuleiro (afogamento nao vira
        # vitoria por tempo de quem reivindica). Beta 346 (juiz):
        # bandeira gravada do bot caiu antes do mate -- timeout.
        if board.is_game_over() and not _claim_bot_flag:
            settled_terminal = _settle_expired_clock(conn, game_id, row, username)
            if settled_terminal:
                payload = settled_terminal[0].get_json() or {}
                payload['success'] = True
                payload['game_over'] = True
                return jsonify(payload)

        # Beta 162 (300#39): bandeira do lado da vez num caminho só
        # (selo/moedas de quem reivindica, como antes).
        _current_time = (white_time if turn == 'w' else black_time) - elapsed
        # Beta 295: reivindicar contra o bot na vez dele nao derruba
        # a bandeira pela ausencia do jogador (resgate cobra o
        # pensamento do bot, nao o tempo fora do app).
        _bot_to_move = game_type == 'bot' and (
            (turn == 'w' and str(white_user).startswith('Bot:'))
            or (turn == 'b' and str(black_user).startswith('Bot:')))
        if _bot_to_move:
            _current_time = white_time if turn == 'w' else black_time
        # Beta 346: contra o bot, bandeira em <= 0 gravado (sem
        # graca); humano/PvP seguem com a graca de lag.
        if _claim_bot_flag or (bot_clock_expired(_current_time) if _bot_to_move
                else clock_expired(_current_time)):
            _settled = _settle_flag_timeout(
                conn, board=board,
                flagged_color=_claim_bot_flag or (
                    'white' if turn == 'w' else 'black'),
                game_id=game_id, guard_last_move_time=last_move_time,
                game_type=game_type, white_user=white_user,
                black_user=black_user, time_initial=time_initial,
                time_increment=time_increment, history=history,
                bot_rating=bot_rating, classic_bot_rating=bot_rating,
                classic_mode=classic_mode,
                classic_bot_number=classic_bot_number,
                bot_seal=bot_seal, actor=username,
                bot_coin_user=username,
                bot_coin_is_white=white_user == username,
                seal_user=username,
                seal_winner_colors=tuple(
                    _color for _color, _user in
                    (('white', white_user), ('black', black_user))
                    if _user == username),
                clear_offers=False, touch_updated_at=True)
            winner, reason = _settled['winner'], _settled['reason']
            if not _settled['claimed']:
                fresh = conn.execute("SELECT status, winner, termination_reason FROM games WHERE CAST(id AS TEXT) = ?", (game_id,)).fetchone()
                if fresh:
                    return jsonify({"success": True, "status": _as_text(fresh['status']), "winner": _as_text(fresh['winner']),
                                    "reason": _as_text(fresh['termination_reason']), "missions_completed": [],
                                    "rating_change": 0, "new_rating": None, "classic_rating_change": 0,
                                    "earned_coins": 0, "game_over": True})
                return jsonify({"error": "Partida sem relógio ativo."}), 400
            return jsonify({"success": True, "status": "timeout", "winner": winner, "reason": reason, "missions_completed": _settled['missions_completed'], "rating_change": _settled['rating_change'], "new_rating": _settled['new_user_rating'], "classic_rating_change": _settled['classic_rating_change'], "earned_coins": _settled['earned_coins']})

    return jsonify({"success": False, "message": "O tempo ainda não expirou."})

@game_bp.route('/bot_move', methods=['POST'])
@rate_limit(max_requests=GAME_BOT_MOVE_RATE_LIMIT, window_seconds=GAME_RATE_WINDOW_SECONDS)
def bot_move():
    # Beta 63 (bug profundo): esta rota é a "dica" do treino, mas aceitava
    # QUALQUER FEN do corpo da requisição — conta logada usava o motor como
    # oráculo de qualquer posição (inclusive de partida ranqueada em
    # andamento, copiando a posição da tela). Agora a dica só vale na
    # própria partida de treino: o cliente manda o game_id, o servidor
    # confere dono/tipo/turno e calcula o lance a partir do FEN gravado,
    # ignorando qualquer posição enviada pelo cliente.
    """Dica de lance do motor na propria partida de treino contra bot. Acesso: participante da
    partida (logado ou convidado dono); posicao enviada pelo cliente e ignorada.
    """
    data = _json_dict(request.get_json(silent=True))  # Beta 95: corpo não-objeto não é 500
    username = session.get('username') or session.get('guest_username') or ''
    if not username:
        return jsonify({"error": "Entre na sua conta para continuar."}), 401
    game_id = data.get('game_id')
    if not isinstance(game_id, str) or re.fullmatch(r'[A-Za-z0-9_-]{1,64}', game_id) is None:
        return jsonify({"error": "Partida inválida para a dica."}), 400
    # Beta 104 (MELHORIAS_300 #17): a força da dica NÃO vem do cliente — antes,
    # 'rating' no corpo definia o motor até 3000 numa partida treinada contra
    # bot de 500. Vale o bot_rating gravado da partida (saneado e na faixa).
    with get_db() as conn:
        game = conn.execute(
            f"SELECT {_GAME_ROW_COLUMNS} FROM games WHERE CAST(id AS TEXT) = ?", (game_id,)
        ).fetchone()
    # Beta 135 (500#154): convidado dono da partida contra bot pede a
    # dica mesmo com uma conta (nao participante) logada na sessao.
    if game:
        username = resolve_game_actor(row=game) or username
    if not game or username not in (_as_text(game['white_user']), _as_text(game['black_user'])):
        return jsonify({"error": "A dica só vale na sua própria partida."}), 404
    bot_rating = _safe_int(game['bot_rating'], GAME_BOT_RATING_DEFAULT)
    if not BOT_RATING_MIN <= bot_rating <= BOT_RATING_MAX:
        bot_rating = GAME_BOT_RATING_DEFAULT
    # Torneio contra bots: dica desligada na partida do torneio.
    with get_db() as conn:
        if is_active_tournament_game(conn, game_id):
            return jsonify({"error": "Dica não é permitida em partida de torneio."}), 403
    # Espelha a regra da tela (currentGameHintAllowed): só treino contra bot,
    # sem valer rating e sem ser partida clássica/Bermuda.
    # Beta 346: a dica e do Camargo (guia); contra ele mesmo, sem dica.
    from core.constants import GUIDE_BOT_NUMBER
    if _as_text(game['game_type']) == 'bot' and _safe_int(game['bot_number'], 0) == GUIDE_BOT_NUMBER:
        return jsonify({"error": "Contra mim, sem dica."}), 400
    if _as_text(game['game_type']) != 'bot' or _safe_int(game['rated'], 0):  # Beta 296: bot oficial/Bermuda tambem treina com dica; assistida nao liquida rating/selo
        return jsonify({"error": "Dica só em partida de treino contra o bot."}), 400
    if _as_text(game['status']) != 'active':
        return jsonify({"error": "A partida já terminou."}), 400
    game_fen = _as_text(game['fen'])
    try:
        b = chess.Board(game_fen)
    except (ValueError, TypeError, AssertionError):
        return jsonify({"error": "Posição da partida inválida."}), 400
    actor_is_white = username == _as_text(game['white_user'])
    if b.turn != (chess.WHITE if actor_is_white else chess.BLACK):
        return jsonify({"error": "Aguarde a sua vez para pedir uma dica."}), 400
    if b.is_game_over():
        return jsonify({"error": "A partida já terminou."}), 400
    # Beta 135 (500#104): bandeira do lado da vez caida liquida o
    # timeout (409) ANTES de pensar — dica nao ressuscita partida
    # perdida no relogio nem gasta motor nela. Sem relogio
    # (time_initial=0) nao ha bandeira e a dica segue normal.
    _hint_time_initial = _clamp_time_initial(game['time_initial'])
    if _hint_time_initial > 0:
        _hint_clock = _capped_clock(
            game['white_time'] if b.turn == chess.WHITE else game['black_time'], 0)
        _hint_elapsed = max(0.0, time.time() - _epoch_seconds(
            game['last_move_time'], time.time()))
        if clock_expired(_hint_clock - _hint_elapsed):
            with get_db() as conn:
                begin_scoped_transaction(conn, f"game:{game_id}")
                _fresh = conn.execute(
                    f"SELECT {_GAME_ROW_COLUMNS} FROM games WHERE CAST(id AS TEXT) = ?",
                    (game_id,)).fetchone()
                _settled = (_settle_expired_clock(conn, game_id, _fresh, username)
                            if _fresh else None)
            if _settled is not None:
                return _settled
            return jsonify({"error": "Tempo esgotado!", "success": False,
                            "status": "timeout", "game_over": True}), 409
    # Beta 99: dica não é oráculo de partida valiosa ativa (conta
    # alternativa restaurava a posição ranqueada em treino), igual à
    # análise de posição. Posição inicial é pública e não bloqueia.
    # Beta 141: a posicao VIZINHA (sucessora/antecessora a 1 lance de
    # partida ativa valiosa) tambem bloqueia, como na analise desde a
    # Beta 139 — antes a dica so barrava o tabuleiro exato, e restaurar
    # um lance antes/depois da partida ranqueada furava o anti-oraculo.
    # A conferencia e uma funcao local para ser repetida identica apos
    # o calculo (TOCTOU, ver abaixo), sem duas copias divergirem.
    def _hint_position_blocked() -> bool:
        if b.board_fen() == chess.Board().board_fen():
            return False
        with get_db() as conn:
            active_fens = conn.execute(
                "SELECT fen FROM games WHERE CAST(status AS TEXT) = 'active' AND id != ? "
                "AND (CAST(game_type AS TEXT) = 'pvp' OR COALESCE(CAST(rated AS INTEGER), 0) != 0 "
                "     OR COALESCE(CAST(classic_mode AS TEXT), '') != '') "
                "AND substr(CAST(fen AS TEXT), 1, 32) = ?",  # Beta 136 (500#197)
                (game_id, b.board_fen()[:GAME_FEN_PREFIX_CHARS])).fetchall()  # Beta 205 (300#100)
            for active_row in active_fens:
                try:
                    active_board = chess.Board(_as_text(active_row['fen']))  # Beta 100
                except (ValueError, TypeError, AssertionError):
                    # Beta 121: FEN ativo invalido fail-closed, como na analise.
                    return True
                # Beta 121: mesmo tabuleiro, vez virada, tambem bloqueia.
                if active_board.board_fen() == b.board_fen():
                    return True
            # Beta 141: vizinha a 1 lance (a propria partida de treino
            # nao entra: nao e PvP, ranqueada nem classica).
            return _near_active_valuable(conn, b)

    if _hint_position_blocked():
        return jsonify({"error": "Dica indisponível nesta posição."}), 409
    # Beta 135 (500#104): dica repetida na mesma posicao sai do cache
    # curto sem chamar o motor de novo (a marcacao assisted abaixo
    # continua guardada por status/FEN).
    _hint_key = (game_id, game_fen, bot_rating)
    move_uci = think_ms = None
    with _hint_cache_lock:
        _cached_hint = _hint_cache.get(_hint_key)
        if _cached_hint and _cached_hint[0] > time.monotonic():
            move_uci, think_ms = _cached_hint[1], _cached_hint[2]
    if move_uci is None:
        # Beta 289 (500#204): dica nova paga o orcamento global do
        # motor; dica do cache curto (acima) nao paga.
        _budget_error = _engine_global_budget_response(
            GAME_ENGINE_BUDGET_COST_HINT)
        if _budget_error:
            return _budget_error
        # Volta do juiz 348 (J1): devolve a conexao antes de pensar;
        # a rechecagem TOCTOU e a marcacao assisted abrem outra.
        release_request_db()
        try:
            # Beta 72: motor ocupado na dica é 503, não lance aleatório.
            move_uci, think_ms = _validated_bot_result(b, _bot_move_strict(b, bot_rating, min_think_seconds=0))
        except Exception:
            return jsonify({"error": "O motor de xadrez está temporariamente indisponível."}), 503
        if move_uci:
            with _hint_cache_lock:
                _now_hint = time.monotonic()
                for _key in [k for k, v in _hint_cache.items() if v[0] <= _now_hint]:
                    _hint_cache.pop(_key, None)
                while len(_hint_cache) >= _HINT_CACHE_MAX:
                    _hint_cache.pop(min(_hint_cache, key=lambda k: _hint_cache[k][0]), None)
                _hint_cache[_hint_key] = (_now_hint + _HINT_CACHE_TTL_SECONDS,
                                          move_uci, think_ms)
    if not move_uci:
        return jsonify({"error": "O motor de xadrez está temporariamente indisponível."}), 503
    # Beta 141 (TOCTOU, como analysis/position na Beta 105): partida
    # valiosa criada DURANTE o calculo (ou servida do cache curto) na
    # mesma posicao ou vizinha nao recebe a dica ja calculada. Recheca
    # exato + vizinha antes de entregar e antes de marcar assistida:
    # dica recusada aqui nao penaliza selo/moedas/missoes do treino.
    if _hint_position_blocked():
        return jsonify({"error": "Dica indisponível nesta posição."}), 409
    # Beta 72: a primeira dica marca a partida como assistida (guardado
    # por status='active'), igual ao takeback — sem isso a partida com
    # dica contava para selo/moedas/missões como se fosse limpa. Se a
    # partida encerrou no meio do cálculo, a dica não é entregue.
    # Beta 104 (MELHORIAS_300 #17): se a posição mudou enquanto o motor
    # pensava (lance feito em outra aba), o lance calculado é velho — a
    # marcação só vale sobre o FEN lido no início; diferente disso, 400.
    with get_db() as conn:
        marked = conn.execute(
            "UPDATE games SET assisted = 1, updated_at = CURRENT_TIMESTAMP "
            "WHERE CAST(id AS TEXT) = ? AND CAST(status AS TEXT) = 'active' AND CAST(fen AS TEXT) = ?", (game_id, game_fen))
    if marked.rowcount < 1:
        return jsonify({"error": "A posição mudou; peça a dica de novo."}), 400
    return jsonify({"move": move_uci, "think_time_ms": think_ms})
