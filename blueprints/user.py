"""Usuário: perfil, avatar, loja, promoções, missões, Estudos/gambitos
(sincronização de progresso), modo Clássico/Bermuda e reset/delete.

Moedas/inventário só mudam com guarda de saldo/inventário lido e
rowcount conferido (compra/resgate/presente concorrem entre si).
"""
import base64
import binascii
import bisect
import hashlib
import hmac
import logging
import json
import os
import random
import re
import secrets
import time
import unicodedata
from flask import Blueprint, jsonify, request, session
from core.audit import record_security_event  # Beta 150 (500#76): trilha persistente sem PII
from core.db import begin_scoped_transaction, get_db, delete_club_completely, recalc_club_member_count, sql_placeholders  # Beta 137 (300#88/#93): helpers unicos
from core.constants import (
    SHOP_ITEMS, find_promo_code, limited_promo_storage_keys,
    CLASSIC_MODES, MISSION_DEFINITIONS,
    MISSION_ITEMS, MISSION_ITEM_BY_MISSION,
    CLASSIC_LEGENDS, CLASSIC_OFFICIAL_BOTS, CLASSIC_BONUS_BOTS, CLASSIC_STYLES,
    BOT_SEALS, NAME_EFFECT_ITEMS
)
from core.bot_identity import classic_bot_country, classic_bot_identity
from core.daily_missions import add_daily_progress, daily_payload, daily_definitions, server_today, _ensure_rows as _ensure_daily_rows  # Beta 294: missoes do dia
from core.diplomas import DIPLOMAS, diplomas_payload  # Beta 294: diplomas/vitrine
from core.feature_missions import (  # Beta 352: missoes das funcoes novas
    FEATURE_EVENTS, feature_metrics, sync_feature_missions)
from core.seals import clean_seal_wins  # Beta 349: progresso do titulo = mesma contagem da concessao
from core.pentacoin import DUAL_PRICE_ITEM_NAMES, PENTACOIN_ITEMS, grant_pentacoins  # Beta 294: pentacoin; Ciclo 5: nome dual
from core.packs import PAYMENTS_ENABLED, packs_payload  # Ciclo 2: pacotes R$ desligados
from core.wallet import (  # (C) confirmacao/extrato/desfazer
    UNDO_WINDOW_SECONDS, claim_quote as _claim_quote,
    create_quote as _create_quote, ensure_opening as _ensure_opening,
    record_ledger as _record_ledger)
from core.utilities import UTILITY_DEFS as _UTILITY_DEFS
from core.utilities import (  # Rodada 350 frente extra: utilidades
    BIO_LONG_MAX, FAVORITE_GAMES_MAX, FLAG_COUNTRY_CODES,
    NON_INVENTORY_ITEMS,
    NOTEBOOK_MAX_CHARS, PROFILE_BG_CHOICES, STATUS_MAX_CHARS,
    TITLE_MAX_CHARS, UTILITY_ITEMS, UTILITY_NAMES, can_grant,
    consume_charge,
    grant_utility, utility_active, utility_state)
from core.security import DUMMY_PASSWORD_HASH, check_password_limited, is_reserved_name, confusable_skeleton, username_fold, google_sub_sane, name_has_unsafe_chars, promo_failures, rate_limit, parse_bounded_integer, verify_password  # Beta 136: dummy/promo lockout  # Beta 129 (500#5); Beta 120: esqueleto confusável
from core.engine import elo_expected
from blueprints.auth import is_user_admin, staff_reserved_names  # Integracao 1 (B1/B2): dono/equipe reservados tambem no display
from core.auth_sessions import end_session_response, next_auth_version, revoke_user_sessions  # Beta 121: next_auth_version saneado; Beta 134: reset/delete como logout; Beta 142 (500#65)
from core.config import SECRET_KEY, predictable_promo_code  # Integracao 1 (E4): promo de exemplo nao resgata; Mescla Beta 344: ADMIN_USERS sem uso (staff_reserved_names)
from core.age_gate import account_state as _legal_account_state, kids_sync_allowed as _kids_sync_allowed, public_visible_sql as _public_visible_sql  # Rodada 354/355
_PUBLIC_VISIBLE_U = _public_visible_sql('u')
from core.sanitize import safe_int as _safe_int, as_text as _as_text, json_dict as _json_dict, text_field as _text_field, gift_refund_amount as _gift_refund_amount, gift_paid_with_pentacoins as _gift_paid_penta  # Beta 95: helpers únicos (antes copiados em 6 módulos); Beta 98: text_field

def _utf8_ok(value) -> bool:
    # Beta 95: surrogate solitário no JSON estourava UnicodeEncodeError
    # no check_password_hash (500); senha não-encodável é só inválida.
    try:
        value.encode('utf-8')
        return True
    except (UnicodeEncodeError, AttributeError):
        return False

user_bp = Blueprint('user', __name__)
# Beta 109 (300#135): falha ao ler temas de Estudos/gambitos vai ao log
# (antes virava {} cacheado para sempre, sem rastro).
logger = logging.getLogger('capybara_user')
# Beta 140 (500#76, parcial): mesmo logger de auditoria do auth.py,
# sem PII (sem nick/e-mail/IP) - so tipo do evento.
# Beta 150 (500#76): eventos vao p/ core/audit.py (log + trilha persistente).

# Beta 138 (300#146): os 7 idiomas do jogo na whitelist. Nome de bot
# e nome proprio (igual nas 4 colunas gravadas); ru/de/hi leem a
# coluna latina name_en em vez de cair no portugues sem aviso.
LANGUAGE_COLUMN_WHITELIST = {
    'pt': 'name_pt', 'en': 'name_en', 'es': 'name_es', 'fr': 'name_fr',
    'ru': 'name_en', 'de': 'name_en', 'hi': 'name_en',
}

# Beta 170 (300#100, parcial): numeros de regra do modo Classico/Bermuda
# numa fonte so — antes viviam soltos e repetidos nas funcoes/rotas
# classicas abaixo (700 bots em 10 pontos, rating-semente 400 em 11,
# janela/K/tetos da simulacao, offsets do pareamento). MESMOS valores:
# so o nome mudou, o comportamento e identico. Restam numeros magicos
# de outras areas (perfil/avatar, loja/promo, estudos/missoes).
CLASSIC_BASE_BOT_COUNT = 700  # bots numerados 1..700 por modo (+ bonus depois)
CLASSIC_BOT_LADDER_MIN_RATING = 300  # rating do bot 700 (o mais fraco da escada)
CLASSIC_BOT_LADDER_SPAN = 2550  # escada sobe de 300 ate 2850 no bot 1
CLASSIC_SEED_RATING = 400  # rating inicial do perfil classico e fallback de rating ilegivel/ausente
CLASSIC_SIM_INTERVAL_MINUTES = 10  # uma rodada de simulacao a cada 10 min
CLASSIC_SIM_MAX_ROUNDS = 10  # teto de rodadas acumuladas apos ausencia longa
CLASSIC_SIM_MATCHES_PER_ROUND = 25  # partidas bot x bot por rodada
CLASSIC_SIM_OPPONENT_WINDOW = 250  # adversario simulado dentro de +-250 de rating
CLASSIC_SIM_K_ELITE_THRESHOLD = 2500  # a partir daqui o K da simulacao e o menor
CLASSIC_SIM_K_ELITE = 8
CLASSIC_SIM_K_MID_THRESHOLD = 1800
CLASSIC_SIM_K_MID = 14
CLASSIC_SIM_K_BASE = 28  # K abaixo de 1800
CLASSIC_SIM_RATING_MIN = 200  # piso do rating simulado
CLASSIC_SIM_RATING_MAX = 3000  # teto do rating simulado
CLASSIC_MINUTES_PER_DAY = 1440  # julianday (dias) -> minutos no SQL da simulacao
CLASSIC_RANKING_PLAYERS_LIMIT = 100  # jogadores reais listados no ranking Bermuda
# Ciclo 4: paginacao opt-in do ranking Bermuda (sem parametros =
# legado: 711 bots + top 100). Pagina 1 da tela nova pede 60 bots
# + 20 jogadores; teto de pagina impede pedir os 711 de uma vez.
CLASSIC_RANKING_BOTS_PAGE_LIMIT = 60
CLASSIC_RANKING_PLAYERS_PAGE_LIMIT = 20
CLASSIC_RANKING_PAGE_LIMIT_MAX = 100
CLASSIC_RANKING_PAGE_OFFSET_MAX = 10000
# Ciclo 4: tetos da vitrine nomeados (mensagem 'Escolha ate {n}
# itens.' segue o padrao traduzivel do servidor).
SHOWCASE_LIMIT_DEFAULT = 3
SHOWCASE_LIMIT_PREMIUM = 4
SHOWCASE_LIMIT_MAX = 5  # + util_showcase_slot2 (rodada 350)
SHOP_PACK_CHECKOUT_RATE_LIMIT = 30  # Ciclo 4: teto do checkout (desligado)
SHOP_PACK_CHECKOUT_RATE_WINDOW_SECONDS = 60
CLASSIC_MATCH_DEFAULT_MIN_OFFSET = -100  # faixa padrao do pareamento: -100..+200
CLASSIC_MATCH_DEFAULT_MAX_OFFSET = 200
CLASSIC_MATCH_OFFSET_PARSE_LIMIT = 100000  # teto de parse dos offsets/exclusao (cliente nao manda gigante)
CLASSIC_MATCH_MIN_OFFSET_CEILING = 200  # parse de min_offset aceita ate +200 (validacao exige <= 0)
CLASSIC_MATCH_MAX_OFFSET_FLOOR = -300  # parse de max_offset aceita desde -300 (validacao exige >= 0)
CLASSIC_MATCH_OPEN_OFFSET = 9999  # |offset| >= 9999 abre a faixa daquele lado
CLASSIC_MATCH_OPEN_MAX_RATING = 2147483647  # teto int32 do SQL na faixa aberta para cima
# Beta 289 (500#339): piso efetivo do pareamento Bermuda. A faixa ja
# precisava conter o proprio rating (Beta 141), mas min_offset aberto
# + max_offset 0 = so bot mais fraco, e rerrolar o sorteio (excluir/
# pedir de novo) escolhia o mais fraco da escada para farmar rating/
# moedas/XP. Decisao (delegada por Gabriel, melhor UX): o bot sorteado
# nunca fica mais de 400 abaixo do jogador -- quem esta comecando
# (400) segue pegando o bot de 300, e quem ja e forte nao desce para
# farmar fraco; jogo facil continua existindo dentro da faixa.
CLASSIC_MATCH_MAX_DROP_BELOW_PLAYER = 400  # bot no maximo isto abaixo
CLASSIC_REMATCH_ACCEPT_PROBABILITY = 0.6  # chance estavel (HMAC) de o bot aceitar revanche
CLASSIC_REMATCH_GAME_ID_MAX_LENGTH = 64  # game_id maior que isso nem vai ao banco
CLASSIC_RANKING_RATE_LIMIT = 60  # requisicoes do ranking por janela (rota roda a simulacao)
CLASSIC_MATCH_RATE_LIMIT = 15  # requisicoes de pareamento/revanche por janela
CLASSIC_RATE_WINDOW_SECONDS = 60  # janela dos tetos acima

# Beta 171 (300#100, parcial): numeros de regra do perfil/avatar numa
# fonte so — antes viviam soltos nas rotas /profile/* e na validacao
# estrutural do avatar (teto 4096 repetido em 4 pontos, 30 do nome e
# da bio, custo 100 da troca de nome, faixa 1..4 da musica de fundo e
# tetos de requisicao das 5 rotas). MESMOS valores: so o nome mudou,
# o comportamento e identico. Os numeros de formato de arquivo
# (offsets/marcadores PNG/JPEG/WebP) ficam onde estao: sao a
# especificacao do formato, nao regra do jogo. Restam numeros magicos
# de outras areas (loja/promo, estudos/missoes, custos do social).
AVATAR_MAX_DATA_URL_LENGTH = 1_400_000  # teto do data URL recebido (antes de decodificar)
AVATAR_MAX_RAW_BYTES = 1_048_576  # teto da imagem decodificada (1 MiB, o "maximo 1MB" do erro)
AVATAR_MAX_DIMENSION = 4096  # largura/altura maximas do avatar (anti bomba de descompressao)
AVATAR_PNG_IDAT_MAX_BYTES = 1_400_000  # teto do IDAT acumulado na validacao estrutural do PNG
AVATAR_PNG_DECODED_SLACK_BYTES = 1024  # folga do teto de saida ao descomprimir o IDAT
AVATAR_THUMBNAIL_MAX_DIMENSION = 512  # Beta 228 (500#232): maior lado da miniatura gravada (listas/perfil mostram ~100px)
PROFILE_DISPLAY_NAME_MAX_LENGTH = 30  # nome de exibicao: 1..30 caracteres
PROFILE_BIO_MAX_LENGTH = 30  # bio: ate 30 caracteres
PROFILE_TEXT_CONTROL_CHAR_LIMIT = 32  # ord < 32 (controle) nao entra em nome nem bio
PROFILE_NAME_CHANGE_COST_COINS = 100  # primeira troca gratis; as seguintes custam 100 moedas
PROFILE_AVATAR_RATE_LIMIT = 10  # requisicoes de troca de avatar por janela
PROFILE_NAME_RATE_LIMIT = 10  # requisicoes de troca de nome por janela
PROFILE_BIO_RATE_LIMIT = 10  # requisicoes de troca de bio por janela
PROFILE_SETTINGS_RATE_LIMIT = 20  # requisicoes de preferencias por janela
PROFILE_EQUIP_RATE_LIMIT = 20  # requisicoes de equipar/desequipar por janela
PROFILE_RATE_WINDOW_SECONDS = 60  # janela dos tetos acima
PROFILE_BGM_MIN = 1  # Beta 358: trilha gratis, opcoes 1..7 (antigo 1..4 segue valido)
PROFILE_BGM_MAX = 7

# Beta 172 (300#100, parcial): numeros de regra da loja/promo numa
# fonte so — tetos de requisicao da compra e do resgate, lockout de
# chute do codigo promocional (10 falhas em 15 min por IP+conta) e
# tentativas da escrita guardada com releitura (compra e promo
# unlock_all). MESMOS valores: so o nome mudou, o comportamento e
# identico. Restam estudos/missoes, custos do social e demais
# blueprints.
PURCHASE_RATE_LIMIT = 15  # requisicoes de compra por janela
PURCHASE_WRITE_ATTEMPTS = 3  # tentativas da escrita guardada da compra
PROMO_RATE_LIMIT = 6  # requisicoes de resgate por janela (balde por IP)
PROMO_LOCKOUT_MAX_FAILURES = 10  # falhas de chute antes do lockout
PROMO_LOCKOUT_WINDOW_SECONDS = 900  # janela do lockout (15 min)
PROMO_UNLOCK_WRITE_ATTEMPTS = 3  # tentativas da escrita guardada do unlock_all
SHOP_PROMO_RATE_WINDOW_SECONDS = 60  # janela dos tetos de compra/resgate

# Beta 173 (300#100, parcial): numeros de regra de Estudos/missoes
# numa fonte so — tetos de requisicao das rotas /studies/* e
# /missions*, tetos de IDs por sincronizacao (lista enviada e IDs
# novos por vez, anti-farm), faixa aceita do mission_id no resgate,
# tentativas da escrita guardada do item de missao e formatos
# derivados (sufixo ':fast', prefixo de tema 'gambit_' e dia da
# conquista). Os temas de Estudo e os gambitos contados tambem
# viram constantes (mesma ordem: as contagens e as chaves
# computadas nao mudam). MESMOS valores: so o nome mudou, o
# comportamento e identico e nenhum SQL mudou. Restam custos do
# social e demais blueprints.
STUDY_PROGRESS_RATE_LIMIT = 30  # requisicoes de leitura/sincronizacao de Estudos por janela
STUDY_MAX_SOLVED_IDS_PER_SYNC = 2500  # teto da lista solved_ids enviada
STUDY_MAX_GAMBIT_IDS_PER_SYNC = 500  # teto da lista gambit_ids enviada
STUDY_MAX_FAST_IDS_PER_SYNC = 2500  # teto da lista fast_ids enviada
STUDY_MAX_NEW_IDS_PER_SYNC = 300  # teto de IDs novos por sincronizacao (anti-farm)
# Beta 289 (500#335): o teto por sincronizacao sozinho era inócuo --
# bastava repetir o POST em lotes (o cliente legitimo ja manda lotes
# de 100) para declarar os ~3.000 problemas + todos os ':fast' em
# menos de um minuto e fechar as missoes de Estudos em massa. Agora
# ha teto diario de IDs novos (janela de 24 h pelo solved_at do
# servidor): 400/dia e muito acima do uso humano legitimo (resolver
# 200 problemas num dia, todos rapidos, ainda cabe) e o ':fast' tem
# teto proprio menor, porque "rapido" em massa e a assinatura do
# farm. Decisao (delegada por Gabriel): quem estoura o teto nao perde
# progresso -- o cliente mantem tudo no aparelho e ressincroniza no
# dia seguinte. Ciclo 8: a recusa do teto ganhou code
# study_daily_limit + remaining/fast_remaining (mesmo 400 e mesma
# frase de sempre, cliente antigo ignora os campos novos) p/ o
# front re-fatiar o lote que cabe parcialmente e avisar — sem
# aceitar parcial no servidor (ack do cliente antigo marcaria o
# lote inteiro como sincronizado e o resto nunca subiria).
# Valores 400/150 nao mudam (decisao do Gabriel).
STUDY_MAX_NEW_IDS_PER_DAY = 400  # IDs novos de Estudos por 24 h
STUDY_MAX_NEW_FAST_PER_DAY = 150  # IDs ':fast' novos por 24 h
STUDY_FAST_SUFFIX = ':fast'  # sufixo do registro "resolvido contra o tempo" em study_solved
GAMBIT_THEME_PREFIX = 'gambit_'  # prefixo do tema gravado p/ exercicio de gambito
STUDY_THEMES = ('attack', 'defense', 'mate1', 'mate2', 'mate3',
                'pawn', 'knight', 'bishop', 'queen', 'king')  # temas contados nas missoes de Estudos
GAMBIT_IDS_ALL = ('kings', 'queens', 'evans', 'danish', 'scotch',
                  'budapest', 'benko', 'latvian', 'englund',
                  'smith-morra')  # gambitos contados nas missoes de gambito
MISSION_LIST_RATE_LIMIT = 60  # requisicoes da lista de missoes por janela
MISSION_CLAIM_RATE_LIMIT = 15  # requisicoes de resgate (individual e todos) por janela
MISSION_ID_MIN = 1  # menor mission_id aceito no resgate
MISSION_ID_MAX = 100000  # maior mission_id aceito no resgate (cliente nao manda gigante)
MISSION_ITEM_GRANT_WRITE_ATTEMPTS = 10  # tentativas da escrita guardada do item de missao
MISSION_EARNED_DAY_LENGTH = 10  # caracteres da data (AAAA-MM-DD) na nota de conquista
STUDY_MISSIONS_RATE_WINDOW_SECONDS = 60  # janela dos tetos de Estudos/missoes acima

# Beta 138 (300#145): listas de tabelas do reset/exclusao numa fonte
# so — antes eram 3 copias (reset, delete, pares) e divergiam: o
# convite de clube recebido (club_invites.invitee) so saia no reset
# e sobrevivia a exclusao, herdavel por conta nova homonima.
# Diferencas intencionais ficam explicitas nas listas *_ONLY:
# reset preserva club_bans (reiniciar nao e desbanimento),
# study_solved e missoes de estudo/gambito (anti-farm, ver reset);
# exclusao apaga tudo isso e tambem club_members/missions inteiros.
_ACCOUNT_PURGE_COMMON = (
    ('achievements', 'username'), ('mission_awards', 'username'),
    # Ciclo 3 (P2): rating por modo tambem zera — sem isto o reset
    # mantinha bullet/blitz/rapid e conta nova com o mesmo nick
    # herdava o rating (ranking e fila pareando pelo resíduo).
    ('online_profiles', 'username'),
    ('classic_profiles', 'username'), ('classic_bots', 'username'),
    ('game_rating_results', 'username'), ('game_coin_awards', 'username'),
    ('ranked_queue', 'username'), ('user_presence', 'username'),
    ('auth_sessions', 'username'), ('club_join_requests', 'username'),
    ('game_aborts', 'username'), ('club_messages', 'sender'),
    ('club_challenges', 'creator'), ('game_chat', 'sender'),
    ('club_follows', 'username'), ('club_invites', 'invitee'),
    ('club_poll_votes', 'username'), ('club_event_rsvps', 'username'),
    ('club_message_reactions', 'username'), ('club_war_members', 'username'),
    # Ciclo 4 (A5): vitrine sai tambem no reset — diploma exibido
    # cuja conquista o reset apagou nao fica no perfil publico.
    # Pentacoins, diploma_claims, diaria e pentacoin_grants FICAM
    # no reset de proposito: saldo premium (um dia comprado com
    # dinheiro real nao some ao reiniciar) e anti-farm (resgate
    # nao rearma). So a exclusao apaga esses (DELETE_ONLY abaixo).
    ('user_showcase', 'username'),
    # Rodada 350: utilidades (cargas/validade/favoritas) zeram no
    # reset e saem na exclusao; cofre zera no UPDATE do reset.
    ('shop_utilities', 'username'),
    ('user_favorite_games', 'username'),
    # Beta 147 (500#265): bloqueios proprios saem no reset e na
    # exclusao; bloqueio de terceiro contra quem reseta FICA (reset
    # nao e desbloqueio, mesma ideia do club_bans) e so sai na
    # exclusao, p/ conta nova homonima nao herdar o bloqueio.
    ('user_blocks', 'blocker'),
    # Beta 148 (500#147): mutes proprios saem no reset/exclusao;
    # mute de terceiro contra quem reseta FICA (reset nao e
    # dessilencio) e so sai na exclusao, como o bloqueio acima.
    ('user_mutes', 'muter'),
    # Beta 350: central de imersão zera junto (sequência, recorde,
    # meta, sessões e relatórios não ressuscitam após reset).
    ('immersao_diario', 'username'), ('immersao_recordes', 'username'),
    ('immersao_meta', 'username'), ('immersao_sessoes', 'username'),
    ('immersao_relatorios', 'username'),
    ('immersao_treinos', 'username'),
    ('immersao_serie_partidas', 'criador'),
)
_ACCOUNT_PURGE_DELETE_ONLY = (
    ('club_members', 'username'), ('missions', 'username'),
    ('study_solved', 'username'), ('club_bans', 'username'),
    ('user_blocks', 'blocked'),
    ('user_mutes', 'muted'),
    # Ciclo 1: tabelas da Beta 294 tambem saem na exclusao, senao
    # conta nova com o mesmo nick herda diplomas/vitrine/diaria/grant.
    ('daily_missions', 'username'), ('diploma_claims', 'username'),
    ('pentacoin_grants', 'username'),
    # Torneio contra bots: livro de premio do dia sai na exclusao;
    # no reset fica (anti-farm do teto diario, como a diaria).
    ('bot_tournament_prizes', 'username'),
)
# Tabelas de par (os dois lados saem juntos), identicas nos dois fluxos.
_ACCOUNT_PURGE_PAIRS = (
    ('friend_requests', 'sender', 'recipient'),
    ('messages', 'sender', 'recipient'),
    ('direct_challenges', 'sender', 'recipient'),
    ('gift_requests', 'sender', 'recipient'),
    ('rematch_requests', 'requester', 'opponent'),
    # Beta 350: série da central sai dos dois lados (oponente de bot
    # é número em texto, nunca casa com nick).
    ('immersao_serie', 'criador', 'oponente'),
)


def _purge_account_tables(conn, username, extra=()):
    for table, column in _ACCOUNT_PURGE_COMMON + tuple(extra):
        conn.execute(
            f"DELETE FROM {table} WHERE CAST({column} AS TEXT) = ?",
            (username,))  # CAST: identidade em BLOB tambem sai


def _purge_account_residue(conn, username):
    """Ciclo 3 (P3): resíduo por nick que reset/exclusão apagam.

    Presente da Administração ainda pendente (player_gifts) e as
    marcas password_changed/google_email_changed em server_state
    sobreviviam: conta nova com o mesmo nick resgatava o presente
    do dono anterior e herdava os avisos de troca. No reset o
    pendente tambem sai (resgatar depois furava o teto de moedas/
    inventario zerado do reinicio). Presente ja resgatado/expirado
    fica como historico da Administracao."""
    conn.execute(
        "DELETE FROM player_gifts WHERE CAST(recipient AS TEXT) = ? "
        "AND CAST(status AS TEXT) = 'pending'", (username,))
    conn.execute(
        "DELETE FROM server_state WHERE key IN (?, ?)",
        (f"password_changed:{username.casefold()}",
         f"google_email_changed:{username.casefold()}"))
    # Torneio contra bots: reset/exclusao cancelam o torneio ativo e
    # apagam historico/trofeus junto (senao conta nova homonima herda
    # torneio e titulo do dono anterior).
    from core.bot_tournament import purge_user_tournaments
    purge_user_tournaments(conn, username)
    # Beta 352: torneio online -- sai das salas, abandona os ativos
    # (WO p/ os outros, torneio alheio nao quebra).
    from core.online_tournament import (
        purge_user_tournaments as purge_online_tournaments)
    purge_online_tournaments(conn, username)


def _purge_account_pairs(conn, username):
    for table, first, second in _ACCOUNT_PURGE_PAIRS:
        conn.execute(
            f"DELETE FROM {table} WHERE CAST({first} AS TEXT) = ? "
            f"OR CAST({second} AS TEXT) = ?", (username, username))

def _purge_legal_residue(conn, username, user_id=None):
    """Rodada 354/355: residuos que a exclusao deixava para tras.

    bug_reports, denuncia contra a conta, presentes da
    administracao (qualquer status), banimentos do painel,
    aceites/consentimentos e marcas legais somem; a auditoria do
    painel fica como historico da equipe, mas sem o nick (alvo
    vazio e mencao inteira removida do detalhe, mesmo cuidado do
    purge de clubes). Reusado pela retencao (scripts/retention.py
    via core/retention.py). Roda na transacao do chamador.
    """
    if user_id is None:
        row = conn.execute(
            "SELECT id FROM users WHERE CAST(username AS TEXT) = ?",
            (username,)).fetchone()
        user_id = row['id'] if row else None
    conn.execute(
        "DELETE FROM bug_reports WHERE CAST(username AS TEXT) = ?",
        (username,))
    conn.execute(
        "DELETE FROM message_reports "
        "WHERE CAST(reported_user AS TEXT) = ?", (username,))
    # Juiz 2 (9): denuncia feita pela conta excluida perde autor E
    # conteudo (motivo/snapshot); so fica a linha vazia p/ estatistica
    # de volume. Retencao declarada na Politica: nenhuma denuncia
    # aberta guarda conteudo do denunciante apos a exclusao.
    conn.execute(
        "UPDATE message_reports SET reporter = '', reason = '', "
        "content_snapshot = '' "
        "WHERE CAST(reporter AS TEXT) = ?", (username,))
    conn.execute(
        "DELETE FROM player_gifts WHERE CAST(recipient AS TEXT) = ?",
        (username,))
    conn.execute(
        "DELETE FROM player_bans WHERE CAST(username AS TEXT) = ?",
        (username,))
    # (C) moderacao/carteira: denuncia contra a conta e sancao/
    # recurso somem; denuncia feita por ela fica anonimizada.
    conn.execute(
        "DELETE FROM moderation_reports "
        "WHERE CAST(reported_user AS TEXT) = ?", (username,))
    conn.execute(
        "UPDATE moderation_reports SET reporter = '', detail = '', "
        "snapshot = '', context_snapshot = '' "
        "WHERE CAST(reporter AS TEXT) = ?", (username,))
    for _table in ('moderation_sanctions', 'moderation_appeals',
                   'wallet_ledger', 'shop_purchases', 'shop_quotes',
                   'payment_orders'):
        conn.execute(
            f"DELETE FROM {_table} WHERE CAST(username AS TEXT) = ?",
            (username,))
    if user_id is not None:
        conn.execute(
            "DELETE FROM legal_acceptances WHERE user_id = ?",
            (user_id,))
        conn.execute(
            "DELETE FROM guardian_consents WHERE child_user_id = ? "
            "OR guardian_user_id = ?", (user_id, user_id))
        # Filho de responsavel excluido: vinculo some, conta da
        # crianca fica restrita e sem sync ate novo responsavel.
        conn.execute(
            "UPDATE users SET guardian_user_id = NULL, "
            "kids_sync_consent = 0 WHERE guardian_user_id = ?",
            (user_id,))
    mention = re.compile(
        r'(?<![\w.\-])' + re.escape(username) + r'(?![\w.\-])')
    for row in conn.execute(
            "SELECT id, detail FROM admin_audit_log "
            "WHERE CAST(target_user AS TEXT) = ?",
            (username,)).fetchall():
        detail = mention.sub('', _as_text(row['detail']))
        conn.execute(
            "UPDATE admin_audit_log SET target_user = '', "
            "detail = ? WHERE id = ?", (detail, row['id']))
    conn.execute(
        "DELETE FROM server_state WHERE key IN (?, ?, ?, ?, ?, ?)",
        (f"welcome_coins:{username.casefold()}",
         f"reset_topup:{username.casefold()}",
         f"terms_accepted:{username.casefold()}",
         f"seal_reset:{username.casefold()}",
         f"password_changed:{username.casefold()}",
         f"google_email_changed:{username.casefold()}"))


def _stored_coins(conn, username, fallback):
    """Beta 109 (300#132): saldo da resposta relido do banco, não calculado
    da leitura inicial — escrita concorrente/trigger entre leitura e
    UPDATE fazia a resposta mentir o saldo gravado."""
    row = conn.execute("SELECT coins FROM users WHERE CAST(username AS TEXT) = ?",
                       (username,)).fetchone()
    return _safe_int(row['coins']) if row else fallback


def _display_name_changes_sane(raw) -> int:
    """Beta 141 (500#322): contador de trocas de nome, fail-closed.

    Só zero legível (int 0, float integral 0.0, texto/BLOB '0') vale a
    troca grátis. Ilegível ('lixo', NULL, BLOB podre, float fracionário
    ou não-finito), negativo e bool contam como >= 1, ou seja, cobram:
    antes o _safe_int(..., 0) devolvia a troca grátis a cada corrupção
    do contador. Valor legível gigante é limitado para o incremento
    (+1 no UPDATE) nunca estourar a coluna; sequencial normal segue
    cobrando a cada troca.
    """
    if isinstance(raw, bool):
        return 1
    if isinstance(raw, int):
        return min(raw, 1_000_000) if raw >= 0 else 1
    if isinstance(raw, float):
        if raw == raw and abs(raw) != float('inf') and raw.is_integer() and raw >= 0:
            return min(int(raw), 1_000_000)
        return 1
    text = _as_text(raw)
    if text and all(char in '0123456789' for char in text):
        # Sem int() em texto gigante: acima de 7 dígitos já é o teto.
        digits = text.lstrip('0') or '0'
        return min(int(digits), 1_000_000) if len(digits) <= 7 else 1_000_000
    return 1


def parse_inventory(raw) -> set:
    try:
        parsed = json.loads(raw or '[]')
    except (TypeError, ValueError):
        return set()
    return {item for item in parsed if isinstance(item, str)} if isinstance(parsed, list) else set()




def _refund_pending_gifts_to_recipient(conn, username) -> None:
    """Estorna presentes pendentes RECEBIDOS por quem reinicia/exclui.

    O DELETE de gift_requests do reset/delete apagava o presente
    pendente sem devolver item_price+fee ao remetente (moedas sumiam).
    Mesmo padrão de social.py (respond/sweep): a reivindicação é o
    UPDATE de status com rowcount conferido — só credita quem
    reivindicou, sem estorno duplicado. Auto-presente
    (sender == recipient) não estorna aqui: no reset ele cai no
    cancelamento do enviado (Beta 131, sem duplicar); na exclusão
    a conta some junto. CAST/_as_text: sender/recipient/status
    gravados em BLOB casam e a comparação sender != username é
    feita já decodificada.
    """
    for gift in conn.execute(
            "SELECT id, sender, status, item_id, item_price, fee FROM gift_requests "
            "WHERE CAST(recipient AS TEXT) = ?", (username,)).fetchall():
        sender = _as_text(gift['sender'])
        if sender == username or _as_text(gift['status']) != 'pending':
            continue
        claimed = conn.execute(
            "UPDATE gift_requests SET status = 'declined', "
            "responded_at = CURRENT_TIMESTAMP "
            "WHERE id = ? AND CAST(status AS TEXT) = 'pending'",
            (gift['id'],))
        if claimed.rowcount == 1:
            # Ciclo 2: estorno na moeda certa (presente pentacoin
            # estornava em camarcoins e o remetente perdia os P).
            # Ciclo 3 (P11): preco-duplo estorna na moeda PAGA.
            _penta = _gift_paid_penta(gift['item_id'], gift['item_price'],
                                      gift['fee'], SHOP_ITEMS,
                                      PENTACOIN_ITEMS)
            _column = 'pentacoins' if _penta else 'coins'
            _refund = _gift_refund_amount(
                gift['item_id'], gift['item_price'], gift['fee'],
                PENTACOIN_ITEMS if _penta else SHOP_ITEMS,
                fee_cap=1 if _penta else 50)
            conn.execute(
                # Ciclo 10: clamp int4 (idem moedas).
                f"UPDATE users SET {_column} = CASE WHEN COALESCE(CAST({_column} AS INTEGER), 0) > 2147483647 - ? THEN 2147483647 ELSE COALESCE(CAST({_column} AS INTEGER), 0) + ? END "
                "WHERE CAST(username AS TEXT) = ?",
                (_refund, _refund, sender))


def _cancel_pending_gifts_sent_by(conn, username):
    """Beta 131 (500#325): cancela presente pendente ENVIADO por quem
    reinicia e devolve o total a estornar ao remetente (ele mesmo).

    Antes o DELETE de gift_requests do reset apagava o pendente
    enviado sem devolver item_price+fee — moeda sumia. A
    reivindicação é o UPDATE de status com rowcount conferido,
    como no recebido: só soma quem reivindicou, sem duplicar
    (auto-presente incluso uma vez só). NÃO credita aqui: quem
    chama (reset) soma o total ao saldo ANTES do teto/top-up de
    moedas do reinício, senão reset viraria farm (presenteia,
    reseta, recebe estorno + reposição). Na exclusão de conta
    este caminho não roda — a conta e o saldo somem juntos.
    """
    total = 0
    total_penta = 0  # Ciclo 2: estorno pentacoin separado (moeda certa)
    for gift in conn.execute(
            "SELECT id, status, item_id, item_price, fee FROM gift_requests "
            "WHERE CAST(sender AS TEXT) = ?", (username,)).fetchall():
        if _as_text(gift['status']) != 'pending':
            continue
        claimed = conn.execute(
            "UPDATE gift_requests SET status = 'declined', "
            "responded_at = CURRENT_TIMESTAMP "
            "WHERE id = ? AND CAST(status AS TEXT) = 'pending'",
            (gift['id'],))
        if claimed.rowcount == 1:
            if _gift_paid_penta(gift['item_id'], gift['item_price'],
                                gift['fee'], SHOP_ITEMS, PENTACOIN_ITEMS):
                total_penta += _gift_refund_amount(
                    gift['item_id'], gift['item_price'], gift['fee'],
                    PENTACOIN_ITEMS, fee_cap=1)
            else:
                total += _gift_refund_amount(
                    gift['item_id'], gift['item_price'], gift['fee'], SHOP_ITEMS)
    return total, total_penta


def _succeed_or_delete_led_clubs(conn, username: str) -> list:
    """Beta 141 (500#326): sucessão dos clubes liderados por `username`.

    Extraído do reset e reusado no delete: líder que sai transfere a
    liderança ao sucessor (vice -> colíder -> membro mais antigo, com
    conta existente); só apaga o clube inteiro quando não há sucessor.
    Antes o delete apagava o clube com todos os membros dentro, ao
    contrário do reset. Roda dentro da transação do chamador (BEGIN
    IMMEDIATE + trava user:{username}), então leitura do sucessor e
    transferência são atômicas com o resto do reset/delete; o
    _purge_club_references do chamador roda depois e só limpa as
    referências de quem saiu (founder/destaque/mensagens), sem tocar
    no sucessor. CAST casa leader/username/role em BLOB. Devolve os
    ids dos clubes transferidos, para recálculo de member_count.
    """
    transferred = []
    for led in conn.execute(
            "SELECT id FROM clubs WHERE CAST(leader AS TEXT) = ?",
            (username,)).fetchall():
        club_id = led['id']
        successor = conn.execute(
            "SELECT cm.username AS username FROM club_members cm "
            "JOIN users u ON CAST(u.username AS TEXT) = CAST(cm.username AS TEXT) "
            "WHERE cm.club_id = ? AND CAST(cm.username AS TEXT) <> ? "
            "AND CAST(cm.username AS TEXT) <> '' "
            "ORDER BY CASE CAST(cm.role AS TEXT) WHEN 'vice' THEN 0 WHEN 'coleader' THEN 1 ELSE 2 END, "
            "CASE WHEN cm.joined_at IS NULL THEN 1 ELSE 0 END, "
            "CAST(cm.joined_at AS TEXT) ASC, CAST(cm.username AS TEXT) ASC LIMIT 1",
            (club_id, username)).fetchone()
        successor_name = _as_text(successor['username']) if successor else ''
        if successor_name:
            conn.execute("UPDATE clubs SET leader = ? WHERE id = ?",
                         (successor_name, club_id))
            conn.execute(
                "UPDATE club_members SET role = 'leader' WHERE club_id = ? AND CAST(username AS TEXT) = ?",
                (club_id, successor_name))
            transferred.append(club_id)
        else:
            delete_club_completely(conn, club_id)
    return transferred


def _purge_club_references(conn, username: str) -> None:
    """Beta 72: limpa/anonimiza as referências ao username nas tabelas
    novas de clube (Beta 71) que reset/delete não alcançavam. Conteúdo do
    clube (enquete, evento, guerra) fica, sem o autor; participação e
    mensagens do usuário somem, como já acontecia com club_messages.
    Exceção documentada: o histórico em `games` é preservado no reset
    (e anonimizado no delete), como já era o desenho."""
    # Mensagem fixada do usuário: desfixa antes de apagar as mensagens.
    # Beta 116 (S9): CAST em todas as referências abaixo — sender/
    # created_by/banned_by/founder/featured_member em BLOB escapavam
    # do purge e o nome sobrevivia ao reset/delete.
    conn.execute(
        "UPDATE clubs SET pinned_message_id = NULL WHERE pinned_message_id IN "
        "(SELECT id FROM club_messages WHERE CAST(sender AS TEXT) = ?)", (username,))
    # Beta 72: reações (de qualquer pessoa) às mensagens apagadas do
    # usuário não ficam órfãs apontando para mensagem inexistente.
    conn.execute(
        "DELETE FROM club_message_reactions WHERE message_id IN "
        "(SELECT id FROM club_messages WHERE CAST(sender AS TEXT) = ?)", (username,))
    for table, column in (
            ('club_events', 'actor'), ('club_war_messages', 'sender'),
            ('club_invites', 'inviter')):
        conn.execute(f"DELETE FROM {table} WHERE CAST({column} AS TEXT) = ?", (username,))  # Beta 115: BLOB
    for table in ('club_polls', 'club_calendar_events',
                  'club_tournaments', 'club_wars'):
        conn.execute(f"UPDATE {table} SET created_by = '' WHERE CAST(created_by AS TEXT) = ?",
                     (username,))
    # Banimento imposto pelo usuário continua valendo, sem o autor.
    conn.execute("UPDATE club_bans SET banned_by = '' WHERE CAST(banned_by AS TEXT) = ?",
                 (username,))
    for column in ('white_user', 'black_user'):
        conn.execute(f"UPDATE club_war_games SET {column} = '' WHERE CAST({column} AS TEXT) = ?",
                     (username,))
    conn.execute("UPDATE clubs SET founder = '' WHERE CAST(founder AS TEXT) = ?", (username,))
    conn.execute("UPDATE clubs SET featured_member = '' WHERE CAST(featured_member AS TEXT) = ?",
                 (username,))
    # Beta 109 (300#124): detail de evento é estruturado ("alvo:cargo") e
    # notas/watchlist são texto da liderança que pode citar o nome — remove
    # só a menção inteira. O REPLACE antigo era substring: apagar "ana"
    # mutilava "anabela" ("bela") no feed e nas notas de terceiros.
    mention = re.compile(r'(?<![\w.\-])' + re.escape(username) + r'(?![\w.\-])')
    for row in conn.execute("SELECT id, detail FROM club_events").fetchall():
        detail = _as_text(row['detail'])
        if username in detail and mention.search(detail):
            conn.execute("UPDATE club_events SET detail = ? WHERE id = ?",
                         (mention.sub('', detail), row['id']))
    for row in conn.execute(
            "SELECT id, officer_notes, watchlist FROM clubs").fetchall():
        for column in ('officer_notes', 'watchlist'):
            text = _as_text(row[column])
            if username in text and mention.search(text):
                conn.execute(f"UPDATE clubs SET {column} = ? WHERE id = ?",
                             (mention.sub('', text), row['id']))

def classic_bot_rating(bot_number: int) -> int:
    # Beta 95: domínio válido é 1..700+bônus; fora dele, clamp em vez de
    # extrapolar a fórmula (bot 0 devolvia rating acima do teto).
    bot_number = max(1, min(_safe_int(bot_number, 1) or 1, CLASSIC_BASE_BOT_COUNT + len(CLASSIC_BONUS_BOTS)))
    if len(CLASSIC_LEGENDS) < bot_number <= len(CLASSIC_LEGENDS) + len(CLASSIC_OFFICIAL_BOTS):
        return CLASSIC_OFFICIAL_BOTS[bot_number - len(CLASSIC_LEGENDS) - 1][1]
    if CLASSIC_BASE_BOT_COUNT < bot_number <= CLASSIC_BASE_BOT_COUNT + len(CLASSIC_BONUS_BOTS):
        return CLASSIC_BONUS_BOTS[bot_number - CLASSIC_BASE_BOT_COUNT - 1][1]
    return round(CLASSIC_BOT_LADDER_MIN_RATING
                 + (CLASSIC_BASE_BOT_COUNT - bot_number)
                 * CLASSIC_BOT_LADDER_SPAN / (CLASSIC_BASE_BOT_COUNT - 1))

def _classic_profile_needs_write(conn, username: str) -> bool:
    """Beta 120: pré-checagem SOMENTE-LEITURA do ensure_classic_profile.

    GET /missions e /classic/ranking chamam o ensure a cada abertura;
    com perfis+missões+bots completos ele tomava a trava de escrita e
    rodava milhares de INSERT OR IGNORE à toa (sob trava externa o GET
    esperava/500). Aqui só SELECT: falta qualquer peça -> True e o
    caminho de escrita antigo garante só o que falta. Sem conta ->
    False (nada a criar, como o Beta 109 já decidia sob a trava)."""
    if not conn.execute("SELECT 1 FROM users WHERE CAST(username AS TEXT) = ?",
                        (username,)).fetchone():
        return False
    modes = {_as_text(r['mode']) for r in conn.execute(
        "SELECT mode FROM classic_profiles WHERE CAST(username AS TEXT) = ?",
        (username,))}
    if not set(CLASSIC_MODES) <= modes:
        return True
    # mission_id pode vir int, texto ou BLOB: normaliza para texto.
    mission_ids = {(_as_text(r['mission_id'])
                    if isinstance(r['mission_id'], (str, bytes))
                    else str(r['mission_id']))
                   for r in conn.execute(
        "SELECT mission_id FROM missions WHERE CAST(username AS TEXT) = ?",
        (username,))}
    if not {str(m.id) for m in MISSION_DEFINITIONS} <= mission_ids:
        return True
    # Bots completos = números 1..700+bônus distintos em CADA modo.
    expected_bots = CLASSIC_BASE_BOT_COUNT + len(CLASSIC_BONUS_BOTS)
    bot_counts = {_as_text(r['mode']): _safe_int(r['n']) for r in conn.execute(
        "SELECT CAST(mode AS TEXT) AS mode, "
        "COUNT(DISTINCT CAST(bot_number AS INTEGER)) AS n "
        "FROM classic_bots WHERE CAST(username AS TEXT) = ? "
        "AND CAST(bot_number AS INTEGER) BETWEEN 1 AND ? "
        "GROUP BY CAST(mode AS TEXT)", (username, expected_bots))}
    return any(bot_counts.get(mode, 0) < expected_bots for mode in CLASSIC_MODES)


def _insert_missions_missing(conn, username: str) -> None:
    # Beta 300: era executemany de ~101 INSERTs (1 round-trip cada no
    # PostgreSQL, Render<->Neon); agora 1 consulta VALUES...WHERE NOT
    # EXISTS, mesmo padrao da Beta 290 em game.py. A guarda via CAST
    # segue igual (Beta 119: missao gemea em BLOB nao duplica).
    if not MISSION_DEFINITIONS:
        return
    _values_sql = ', '.join('(?, ?)' for _m in MISSION_DEFINITIONS)
    _params = []
    for _m in MISSION_DEFINITIONS:
        _params.extend((username, _m.id))
    conn.execute(
        f"WITH v(username, mission_id) AS (VALUES {_values_sql}) "
        "INSERT INTO missions (username, mission_id) "
        "SELECT v.username, v.mission_id FROM v WHERE NOT EXISTS "
        "(SELECT 1 FROM missions WHERE CAST(missions.username AS TEXT) = CAST(v.username AS TEXT) "
        "AND CAST(missions.mission_id AS TEXT) = CAST(v.mission_id AS TEXT))",
        _params)


def _insert_classic_bots_missing(cursor, rows) -> None:
    # Beta 300: era executemany de ~2.133 INSERTs na semeadura de conta
    # nova (medido na 299: 2.237 INSERTs / 2.249 SQL na 1a carga do
    # ranking Bermuda). Agora lotes de 80 linhas em
    # VALUES...WHERE NOT EXISTS (~27 consultas p/ conta nova), com a
    # mesma guarda via CAST da Beta 124. Copia e semente sao chamadas
    # separadas de proposito: dentro de 1 INSERT em lote o NOT EXISTS
    # nao enxerga as linhas do proprio lote, entao a copia (rating
    # evoluido do blitz) precisa gravar antes de a semente rodar.
    _cols = ('username', 'bot_number', 'mode', 'name_pt', 'name_en',
             'name_es', 'name_fr', 'rating', 'style')
    _col_sql = ', '.join(_cols)
    _sel_sql = ', '.join(f'v.{_c}' for _c in _cols)
    for _start in range(0, len(rows), 80):
        _chunk = rows[_start:_start + 80]
        _values_sql = ', '.join('(?, ?, ?, ?, ?, ?, ?, ?, ?)' for _row in _chunk)
        _params = [_value for _row in _chunk for _value in _row]
        cursor.execute(
            f"WITH v({_col_sql}) AS (VALUES {_values_sql}) "
            f"INSERT INTO classic_bots ({_col_sql}) "
            f"SELECT {_sel_sql} FROM v WHERE NOT EXISTS "
            "(SELECT 1 FROM classic_bots WHERE CAST(classic_bots.username AS TEXT) = CAST(v.username AS TEXT) "
            "AND CAST(classic_bots.bot_number AS TEXT) = CAST(v.bot_number AS TEXT) "
            "AND CAST(classic_bots.mode AS TEXT) = CAST(v.mode AS TEXT))",
            _params)


_CLASSIC_PROFILE_OK_CACHE = {}
_CLASSIC_SIM_PEEK_CACHE = {}
_CLASSIC_CACHE_MAX = 2000


def invalidate_classic_profile_cache(username: str) -> None:
    """Ciclo 8 (adversarial P2): reset/exclusao apagam
    classic_profiles/classic_bots, mas o fast-path em memoria
    seguia dizendo "perfil completo" por ate 300 s — ranking
    Bermuda vazio e matchmake 404 apos reset e apos excluir +
    recriar o mesmo nick. Quem apaga/recria a conta chama isto
    DEPOIS do commit (antes, um poll concorrente releria o perfil
    antigo ainda nao commitado e regravava o cache). Limpar a
    mais e seguro: so custa a pre-checagem de leitura de sempre.
    Caixa diferente do nick tambem sai (recriacao pode mudar a
    caixa; a chave do cache e o username da sessao). Cache segue
    por processo: reset num worker nao limpa o outro (teto segue
    os 300 s de sempre, sem perder o ganho do fast-path)."""
    if not isinstance(username, str) or not username:
        return
    folded = username.casefold()
    for key in [k for k in _CLASSIC_PROFILE_OK_CACHE
                if isinstance(k, str) and k.casefold() == folded]:
        _CLASSIC_PROFILE_OK_CACHE.pop(key, None)
    for key in [k for k in _CLASSIC_SIM_PEEK_CACHE
                if isinstance(k, tuple) and k
                and isinstance(k[0], str)
                and k[0].casefold() == folded]:
        _CLASSIC_SIM_PEEK_CACHE.pop(key, None)


def ensure_classic_profile(username: str):
    # Beta 120 / Beta 331: fast-path em memoria + leitura — evita abrir conexao extra a cada poll do ranking.
    now = time.time()
    cached_until = _CLASSIC_PROFILE_OK_CACHE.get(username, 0.0)
    if cached_until > now:
        return
    with get_db() as conn:
        if not _classic_profile_needs_write(conn, username):
            if len(_CLASSIC_PROFILE_OK_CACHE) >= _CLASSIC_CACHE_MAX:
                _CLASSIC_PROFILE_OK_CACHE.clear()
            _CLASSIC_PROFILE_OK_CACHE[username] = now + 300.0
            return
    with get_db() as conn:
        begin_scoped_transaction(conn, f"classic:{username}")
        cursor = conn.cursor()
        # Beta 109 (300#125): sem conta não cria perfil/missões/bots
        # fantasma (eram 2.133 linhas para um username inexistente); a
        # consulta de rating/calibrated era morta (seed é sempre 400).
        if not cursor.execute("SELECT 1 FROM users WHERE CAST(username AS TEXT) = ?",
                              (username,)).fetchone():
            return
        seed_rating = CLASSIC_SEED_RATING
        # Beta 117: perfil/missao em BLOB nao casa a PK do INSERT OR
        # IGNORE (duplicava e resetava); insert so sem linha via CAST.
        # Beta 300: perfis em 1 consulta VALUES (era 1 INSERT por modo;
        # mesmo padrao dos bots/missoes, guarda via CAST igual).
        _profile_values = ', '.join('(?, ?, ?)' for _mode in CLASSIC_MODES)
        _profile_params = []
        for _mode in CLASSIC_MODES:
            _profile_params.extend((username, _mode, seed_rating))
        cursor.execute(
            f"WITH v(username, mode, rating) AS (VALUES {_profile_values}) "
            "INSERT INTO classic_profiles (username, mode, rating) "
            "SELECT v.username, v.mode, v.rating FROM v WHERE NOT EXISTS "
            "(SELECT 1 FROM classic_profiles WHERE CAST(classic_profiles.username AS TEXT) = CAST(v.username AS TEXT) "
            "AND CAST(classic_profiles.mode AS TEXT) = CAST(v.mode AS TEXT))",
            _profile_params)
        _insert_missions_missing(cursor, username)
        # Beta 124: o atalho "blitz com >=700 linhas" nao reparava bot
        # faltante (contagem inflada por numeros fora da faixa/gemeas
        # passava, e a copia por modo nao recriava o que faltava no
        # proprio blitz). Agora, ja sob a trava e so quando a
        # pre-checagem apontou falta: 1) copia o blitz existente p/ os
        # outros modos (preserva rating evoluido), 2) semeia o que
        # ainda faltar em qualquer modo. Tudo com NOT EXISTS via CAST
        # (gemea BLOB nao duplica) — fecha tambem o 300#126 (bonus_rows
        # e copia por modo duplicados nos dois ramos).
        blitz_by_number = {}
        for r in cursor.execute(
                "SELECT bot_number, name_pt, name_en, name_es, name_fr, rating, style "
                "FROM classic_bots WHERE CAST(username AS TEXT) = ? "
                "AND CAST(mode AS TEXT) = 'blitz'", (username,)).fetchall():
            number = _safe_int(r['bot_number'], 0)
            if 1 <= number <= CLASSIC_BASE_BOT_COUNT and number not in blitz_by_number:
                blitz_by_number[number] = r
        copy_rows = [
            (username, number, mode, _as_text(r['name_pt']), _as_text(r['name_en']),
             _as_text(r['name_es']), _as_text(r['name_fr']),
             _safe_int(r['rating'], CLASSIC_SEED_RATING), _as_text(r['style']))
            for number, r in sorted(blitz_by_number.items())
            for mode in CLASSIC_MODES if mode != 'blitz'
        ]
        seed_rows = []
        for bot_number in range(1, CLASSIC_BASE_BOT_COUNT + 1):
            if bot_number <= len(CLASSIC_LEGENDS):
                names = [CLASSIC_LEGENDS[bot_number - 1]] * 4
            elif bot_number <= len(CLASSIC_LEGENDS) + len(CLASSIC_OFFICIAL_BOTS):
                names = [CLASSIC_OFFICIAL_BOTS[bot_number - len(CLASSIC_LEGENDS) - 1][0]] * 4
            else:
                names = [classic_bot_identity(bot_number)[0]] * 4
            for mode in CLASSIC_MODES:
                seed_rows.append((username, bot_number, mode, *names,
                                  classic_bot_rating(bot_number),
                                  CLASSIC_STYLES[(bot_number - 1) % len(CLASSIC_STYLES)]))
        for index, (name, rating) in enumerate(CLASSIC_BONUS_BOTS, 1):
            for mode in CLASSIC_MODES:
                seed_rows.append((username, CLASSIC_BASE_BOT_COUNT + index, mode, name, name, name, name,
                                  rating, CLASSIC_STYLES[(index - 1) % len(CLASSIC_STYLES)]))
        # Copia primeiro (rating evoluido), semente depois (so faltante).
        # Beta 300: lotes VALUES via helper (era executemany linha a
        # linha, ~2.133 INSERTs); copia e semente em chamadas separadas
        # de proposito — ver _insert_classic_bots_missing.
        _insert_classic_bots_missing(cursor, copy_rows)
        _insert_classic_bots_missing(cursor, seed_rows)

def _simulate_bot_matches(ratings: dict, matches: int, rng=random) -> None:
    """Simula `matches` partidas bot x bot mexendo em `ratings`.

    Beta 152 (300#128): antes cada partida copiava list(ratings) e
    varria os ~711 bots p/ achar adversario a +-250 — 250 partidas
    x 711 varreduras dentro da trava de escrita do ranking. Agora
    os bots vivem ordenados por rating e a janela de adversarios
    sai por bisect (log n); o sorteio continua uniforme entre os
    adversarios da janela, sem montar a lista deles. A ordem
    (rating, sequencia) usa sequencia unica p/ nunca comparar
    bot_number de tipos mistos (int/texto/BLOB gemeos no banco).
    Regras iguais as de antes: expectativa Elo, K por faixa,
    rating preso entre 200 e 3000 (Beta 135, 500#341)."""
    keys = list(ratings)
    if len(keys) < 2 or matches <= 0:
        return
    seq = {num: index for index, num in enumerate(keys)}
    ordered = sorted((ratings[num], seq[num]) for num in keys)
    for _ in range(matches):
        first_num = keys[rng.randrange(len(keys))]
        first_r = ratings[first_num]
        # Janela [first_r-250, first_r+250] na lista ordenada; a
        # sequencia sentinela (-1 / len) inclui todos os empates
        # de rating nas bordas.
        lo = bisect.bisect_left(ordered, (first_r - CLASSIC_SIM_OPPONENT_WINDOW, -1))
        hi = bisect.bisect_right(ordered, (first_r + CLASSIC_SIM_OPPONENT_WINDOW, len(keys)))
        if hi - lo <= 1:
            continue  # so ele mesmo na janela: sem adversario
        self_idx = bisect.bisect_left(ordered, (first_r, seq[first_num]))
        pick = lo + rng.randrange(hi - lo - 1)
        if pick >= self_idx:
            pick += 1  # pula o proprio bot sem montar lista
        second_r, second_seq = ordered[pick]
        second_num = keys[second_seq]

        expected_1 = elo_expected(first_r, second_r)
        score_1 = 1.0 if rng.random() < expected_1 else 0.0
        k1 = (CLASSIC_SIM_K_ELITE if first_r >= CLASSIC_SIM_K_ELITE_THRESHOLD
              else (CLASSIC_SIM_K_MID if first_r >= CLASSIC_SIM_K_MID_THRESHOLD
                    else CLASSIC_SIM_K_BASE))
        k2 = (CLASSIC_SIM_K_ELITE if second_r >= CLASSIC_SIM_K_ELITE_THRESHOLD
              else (CLASSIC_SIM_K_MID if second_r >= CLASSIC_SIM_K_MID_THRESHOLD
                    else CLASSIC_SIM_K_BASE))
        new_first = min(CLASSIC_SIM_RATING_MAX, max(CLASSIC_SIM_RATING_MIN, round(
            first_r + k1 * (score_1 - expected_1))))
        new_second = min(CLASSIC_SIM_RATING_MAX, max(CLASSIC_SIM_RATING_MIN, round(
            second_r + k2 * ((1.0 - score_1) - (1.0 - expected_1)))))
        # Reposiciona os dois na ordenacao (remove pelos valores
        # antigos, insere pelos novos) e grava no dict do chamador.
        for num, old_r, new_r in ((first_num, first_r, new_first),
                                  (second_num, second_r, new_second)):
            del ordered[bisect.bisect_left(ordered, (old_r, seq[num]))]
            bisect.insort(ordered, (new_r, seq[num]))
            ratings[num] = new_r


def simulate_classic_bots(username: str, mode: str = 'blitz'):
    # Beta 120 / Beta 331: pré-checagem em memoria + somente-leitura — evita 2 conexoes por poll do ranking.
    now = time.time()
    sim_key = (username, mode)
    if _CLASSIC_SIM_PEEK_CACHE.get(sim_key, 0.0) > now:
        return
    with get_db() as conn:
        peek = conn.execute(
            f"SELECT CAST((julianday('now') - julianday(last_simulation)) * {CLASSIC_MINUTES_PER_DAY} AS INTEGER) as elapsed "
            "FROM classic_profiles WHERE CAST(username AS TEXT) = ? AND CAST(mode AS TEXT) = ?",
            (username, mode)).fetchone()
        if not peek or (peek['elapsed'] is not None and 0 <= peek['elapsed'] < CLASSIC_SIM_INTERVAL_MINUTES):
            if len(_CLASSIC_SIM_PEEK_CACHE) >= _CLASSIC_CACHE_MAX:
                _CLASSIC_SIM_PEEK_CACHE.clear()
            _CLASSIC_SIM_PEEK_CACHE[sim_key] = now + 30.0
            return
    with get_db() as conn:
        begin_scoped_transaction(conn, f"classic:{username}:{mode}")
        cursor = conn.cursor()
        profile = cursor.execute(
            f"SELECT last_simulation, CAST((julianday('now') - julianday(last_simulation)) * {CLASSIC_MINUTES_PER_DAY} AS INTEGER) as elapsed FROM classic_profiles WHERE CAST(username AS TEXT) = ? AND CAST(mode AS TEXT) = ?",
            (username, mode)
        ).fetchone()
        if not profile:
            return
        if profile['elapsed'] is None:
            # Beta 99: last_simulation NULL/inválido congelava os bots do
            # modo para sempre; reinicia o relógio da simulação.
            cursor.execute(
                "UPDATE classic_profiles SET last_simulation = CURRENT_TIMESTAMP "
                "WHERE CAST(username AS TEXT) = ? AND CAST(mode AS TEXT) = ? AND julianday(last_simulation) IS NULL",
                (username, mode))
            return
        elapsed_minutes = profile['elapsed'] or 0
        rounds = min(CLASSIC_SIM_MAX_ROUNDS,
                     elapsed_minutes // CLASSIC_SIM_INTERVAL_MINUTES)
        if not rounds:
            return
        # Beta 135 (500#341): bots conferidos ANTES do claim — com
        # menos de 2 bots a simulacao nao roda e o claim antigo
        # queimava o relogio (last_simulation=now) sem simular nada,
        # adiando a rodada de verdade por mais 10 min a cada visita.
        bot_rows = cursor.execute("SELECT bot_number, rating FROM classic_bots WHERE CAST(username AS TEXT) = ? AND CAST(mode AS TEXT) = ?", (username, mode)).fetchall()
        ratings = {r['bot_number']: (_safe_int(r['rating'], CLASSIC_SEED_RATING) or CLASSIC_SEED_RATING) for r in bot_rows}
        if len(ratings) < 2:
            return  # Beta 95: perfil sem bots (purga parcial) não derruba com IndexError  # Beta 80: rating em texto quebrava a simulação a cada ranking/matchmake
        claimed = cursor.execute(
            "UPDATE classic_profiles SET last_simulation = CURRENT_TIMESTAMP WHERE CAST(username AS TEXT) = ? AND CAST(mode AS TEXT) = ? AND last_simulation = ?",
            (username, mode, profile['last_simulation'])
        )
        if claimed.rowcount != 1:
            return
        initial_ratings = dict(ratings)  # Beta 65: guarda da escrita final (comentário abaixo)

        # Beta 152 (300#128): janela por bisect, sem varrer os
        # ~711 bots por partida dentro da trava de escrita.
        _simulate_bot_matches(ratings, rounds * CLASSIC_SIM_MATCHES_PER_ROUND)

        # Beta 65: escrita guardada pelo rating lido no começo da simulação.
        # A liquidação de uma partida Bermuda mexe no rating do bot sob outra
        # trava (game:{id}); sem a guarda, esta escrita absoluta apagava a
        # variação dela. Bot mexido no meio não é atualizado nesta rodada —
        # a próxima simulação lê o valor novo.
        # Beta 299 (latencia): so os bots que a simulacao mudou de
        # verdade entram na escrita, em UPDATE unico por lote (CASE)
        # em vez de um UPDATE por bot (711, a maioria sem mudanca em
        # rodadas curtas de 25 partidas). A guarda por bot segue a
        # mesma da Beta 65: rating = valor lido no inicio; bot mexido
        # por liquidacao no meio nao e sobrescrito. Lote de 80 bots
        # (402 parametros) fica abaixo do teto de variaveis do SQLite.
        _changed_bots = [(num, r) for num, r in ratings.items()
                         if r != initial_ratings[num]]
        for _off in range(0, len(_changed_bots), 80):
            _chunk = _changed_bots[_off:_off + 80]
            _set_case = ' '.join('WHEN ? THEN ?' for _ in _chunk)
            _guard_case = ' '.join('WHEN ? THEN ?' for _ in _chunk)
            _nums = ','.join('?' for _ in _chunk)
            cursor.execute(
                f"UPDATE classic_bots SET rating = CASE bot_number {_set_case} END "
                f"WHERE CAST(username AS TEXT) = ? AND CAST(mode AS TEXT) = ? "
                f"AND bot_number IN ({_nums}) "
                f"AND rating = CASE bot_number {_guard_case} END",
                [p for num, r in _chunk for p in (num, r)]
                + [username, mode]
                + [num for num, _r in _chunk]
                + [p for num, _r in _chunk for p in (num, initial_ratings[num])])

def _avatar_dimensions(kind: str, raw: bytes):
    """Beta 72: dimensões reais do avatar (PNG IHDR / JPEG SOF / WebP).

    Antes só os magic bytes eram conferidos: um PNG de 100000x100000
    (bomba de descompressão no cliente de quem visse o perfil) passava.
    Retorna (largura, altura) ou None se a estrutura não fecha.
    """
    try:
        if kind == 'png':
            if len(raw) < 24 or raw[12:16] != b'IHDR':
                return None
            return (int.from_bytes(raw[16:20], 'big'),
                    int.from_bytes(raw[20:24], 'big'))
        if kind in ('jpeg', 'jpg'):
            pos = 2
            seen_dims = None  # Beta 117: dois SOF furavam o teto
            while pos + 4 <= len(raw):
                if raw[pos] != 0xFF:
                    return None
                marker = raw[pos + 1]
                if marker == 0xDA:  # SOS: dados da imagem; SOF tinha que vir antes
                    return seen_dims
                if marker in (0xD8, 0x01) or 0xD0 <= marker <= 0xD7:
                    pos += 2
                    continue
                length = int.from_bytes(raw[pos + 2:pos + 4], 'big')
                if length < 2 or pos + 2 + length > len(raw):
                    return None
                if marker in (0xC0, 0xC1, 0xC2, 0xC3, 0xC5, 0xC6, 0xC7,
                              0xC9, 0xCA, 0xCB, 0xCD, 0xCE, 0xCF):
                    if length < 7 or seen_dims is not None:
                        return None
                    seen_dims = (int.from_bytes(raw[pos + 7:pos + 9], 'big'),
                                 int.from_bytes(raw[pos + 5:pos + 7], 'big'))
                pos += 2 + length
            return None
        if kind == 'webp':
            if len(raw) < 21:
                return None
            chunk = raw[12:16]
            if chunk == b'VP8X' and len(raw) >= 30:
                return (int.from_bytes(raw[24:27], 'little') + 1,
                        int.from_bytes(raw[27:30], 'little') + 1)
            if chunk == b'VP8 ' and len(raw) >= 30 and raw[23:26] == b'\x9d\x01\x2a':
                return (int.from_bytes(raw[26:28], 'little') & 0x3FFF,
                        int.from_bytes(raw[28:30], 'little') & 0x3FFF)
            if chunk == b'VP8L' and len(raw) >= 25 and raw[20] == 0x2F:
                bits = int.from_bytes(raw[21:25], 'little')
                return ((bits & 0x3FFF) + 1, ((bits >> 14) & 0x3FFF) + 1)
            return None
    except (IndexError, ValueError):
        return None
    return None


def _strip_jpeg_exif(raw: bytes) -> bytes:
    """Beta 72: remove segmentos APP1 de EXIF (GPS/câmera) do JPEG antes
    de gravar o avatar — a foto de perfil não pode vazar localização."""
    if not raw.startswith(b'\xff\xd8'):
        return raw
    out = bytearray(raw[:2])
    pos = 2
    while pos + 4 <= len(raw):
        if raw[pos] != 0xFF:
            break
        marker = raw[pos + 1]
        if marker == 0xDA:  # SOS: resto é a imagem
            # Beta 99: corta tudo depois do EOI (FFD9) — EXIF/metadado
            # colado apos o fim da imagem nao pode ir gravado no avatar.
            # Beta 116 (S14): o rfind mantinha o lixo ENTRE dois EOI
            # (trailing com um segundo FFD9 no fim passava inteiro).
            # Varre o scan de verdade: FF00 é byte escapado, FFD0-D7
            # são RST e FF repetido é padding — nenhum é EOI. Outro
            # marcador é segmento entre scans (JPEG progressivo: DHT/
            # SOS de novo), pulado pelo tamanho; o corte é no PRIMEIRO
            # FFD9 real.
            scan = raw[pos:]
            if len(scan) < 4:
                return bytes(out) + b'\xff\xd9'
            sos_length = int.from_bytes(scan[2:4], 'big')
            if sos_length < 2 or 2 + sos_length > len(scan):
                return bytes(out) + b'\xff\xd9'
            i = 2 + sos_length
            # Beta 119: APPn/COM ENTRE scans (progressivo) tambem sai —
            # antes o segmento era pulado na varredura mas copiado junto
            # no scan[:i+2] final, e o GPS ia gravado no avatar.
            kept = bytearray(scan[:i])
            copy_from = i
            while i < len(scan):
                if scan[i] != 0xFF:
                    i += 1
                    continue
                if i + 1 >= len(scan):
                    break  # FF solto no fim: scan truncado, mantém como veio
                nxt = scan[i + 1]
                if nxt == 0x00 or nxt == 0x01 or 0xD0 <= nxt <= 0xD7:
                    i += 2  # escapado/TEM/RST: dado do scan
                    continue
                if nxt == 0xFF:
                    i += 1  # padding: o próximo FF é o marcador
                    continue
                if nxt == 0xD9:
                    kept += scan[copy_from:i + 2]
                    out += kept
                    return bytes(out)
                # Marcador com segmento entre scans (progressivo).
                if i + 4 > len(scan):
                    kept += scan[copy_from:i]
                    out += kept + b'\xff\xd9'
                    return bytes(out)
                seg_length = int.from_bytes(scan[i + 2:i + 4], 'big')
                if seg_length < 2 or i + 2 + seg_length > len(scan):
                    kept += scan[copy_from:i]
                    out += kept + b'\xff\xd9'
                    return bytes(out)
                if 0xE0 <= nxt <= 0xEF or nxt == 0xFE:
                    kept += scan[copy_from:i]  # descarta APPn/COM
                    i += 2 + seg_length
                    copy_from = i
                else:
                    i += 2 + seg_length
            kept += scan[copy_from:]
            out += kept
            return bytes(out)
        if marker in (0xD8, 0x01) or 0xD0 <= marker <= 0xD7:
            out += raw[pos:pos + 2]
            pos += 2
            continue
        length = int.from_bytes(raw[pos + 2:pos + 4], 'big')
        if length < 2 or pos + 2 + length > len(raw):
            # Beta 99: segmento malformado truncava copiando o resto cru
            # (EXIF/GPS depois do lixo ia gravado). Fecha no EOI e para.
            return bytes(out) + b'\xff\xd9'
        segment = raw[pos:pos + 2 + length]
        # Beta 96: whitelist — APPn (EXIF/XMP/ICC) e COM podem carregar
        # GPS/texto/polyglot; avatar nao precisa de nenhum deles.
        if not (0xE0 <= marker <= 0xEF or marker == 0xFE):
            out += segment
        pos += 2 + length
    # Beta 99: lixo fora de segmento nao e copiado (podia ser EXIF solto).
    return bytes(out) + b'\xff\xd9'


def _strip_png_metadata(raw: bytes) -> bytes:
    """Beta 87 (C4): remove chunks de metadados do PNG (eXIf/tEXt/iTXt/zTXt)
    antes de gravar o avatar — o strip da Beta 72 só cobria o JPEG."""
    if not raw.startswith(b'\x89PNG\r\n\x1a\n'):
        return raw
    out = bytearray(raw[:8])
    pos = 8
    while pos + 8 <= len(raw):
        length = int.from_bytes(raw[pos:pos + 4], 'big')
        chunk_type = raw[pos + 4:pos + 8]
        end = pos + 8 + length + 4
        if length < 0 or end > len(raw):
            return b''  # Beta 109 (300#120): truncado nao grava pela metade
        # Beta 96: whitelist de chunks essenciais (fora iCCP/APNG/desconhecidos).
        if chunk_type in (b'IHDR', b'PLTE', b'IDAT', b'IEND', b'tRNS', b'gAMA', b'cHRM', b'sRGB'):
            out += raw[pos:end]
        pos = end
        if chunk_type == b'IEND':
            break
    # Beta 95: nada depois do IEND é imagem — trailing (metadado colado)
    # era mantido porque out termina no CRC, nunca em b'IEND'.
    # Beta 109: sem IEND a estrutura nao fecha — invalido, nao parcial.
    return bytes(out) if out.endswith(b'\x00\x00\x00\x00IEND\xaeB`\x82') else b'' 


def _strip_webp_metadata(raw: bytes) -> bytes:
    """Beta 87 (C4): remove chunks EXIF/XMP do WebP (recalculando o
    tamanho do RIFF) antes de gravar o avatar.

    Beta 109 (300#120): limpa também as flags EXIF/XMP/ICC do VP8X (o
    chunk sumia mas a flag anunciava metadado que não existe mais) e
    chunk truncado/sobra no fim devolve b'' (imagem inválida) em vez de
    descartar o pedaço em silêncio e gravar um WebP quebrado."""
    if len(raw) < 12 or raw[:4] != b'RIFF' or raw[8:12] != b'WEBP':
        return b''
    out = bytearray(raw[:12])
    pos = 12
    while pos + 8 <= len(raw):
        chunk_type = raw[pos:pos + 4]
        size = int.from_bytes(raw[pos + 4:pos + 8], 'little')
        end = pos + 8 + size + (size % 2)
        if end > len(raw):
            return b''  # chunk truncado: nao grava imagem pela metade
        # Beta 117: whitelist (chunk desconhecido com GPS passava).
        if chunk_type in (b'VP8X', b'VP8 ', b'VP8L', b'ALPH', b'ANIM', b'ANMF'):
            chunk = bytearray(raw[pos:end])
            if chunk_type == b'VP8X' and size >= 1:
                chunk[8] &= ~0x2C  # flags ICC(0x20)|EXIF(0x08)|XMP(0x04)
            out += chunk
        pos = end
    if pos != len(raw):
        return b''  # sobra que nao fecha chunk: estrutura invalida
    out[4:8] = (len(out) - 8).to_bytes(4, 'little')
    return bytes(out)


def _avatar_structure_ok(kind: str, raw: bytes) -> bool:
    """Beta 109 (300#121, parcial): estrutura completa da imagem, não só
    o cabeçalho — PNG só com IHDR, JPEG sem scan e WebP só com VP8X
    passavam e viravam avatar quebrado (e polyglot) no perfil. Sem
    Pillow no deploy, valida chunks/marcadores; a
    decodificação total dos pixels segue pendente na lista."""
    try:
        if kind == 'png':
            # Beta 136 (300#121, parcial): CRC de cada chunk +
            # descompressao do IDAT com teto — PNG com IDAT lixo ou
            # CRC errado passava e virava avatar quebrado. JPEG/WebP
            # seguem so estruturais (sem Pillow no deploy).
            import binascii as _binascii
            import zlib as _zlib
            pos, seen_idat, idat = 8, False, bytearray()
            width = height = 0
            while pos + 8 <= len(raw):
                length = int.from_bytes(raw[pos:pos + 4], 'big')
                chunk_type = raw[pos + 4:pos + 8]
                end = pos + 8 + length + 4
                if end > len(raw):
                    return False
                crc_stored = int.from_bytes(raw[pos + 8 + length:end], 'big')
                if _binascii.crc32(raw[pos + 4:pos + 8 + length]) & 0xffffffff != crc_stored:
                    return False
                if chunk_type == b'IHDR' and length >= 8:
                    width = int.from_bytes(raw[pos + 8:pos + 12], 'big')
                    height = int.from_bytes(raw[pos + 12:pos + 16], 'big')
                if chunk_type == b'IDAT' and length > 0:
                    seen_idat = True
                    idat += raw[pos + 8:pos + 8 + length]
                    if len(idat) > AVATAR_PNG_IDAT_MAX_BYTES:
                        return False
                pos = end
                if chunk_type == b'IEND':
                    if not seen_idat or not (0 < width <= AVATAR_MAX_DIMENSION and 0 < height <= AVATAR_MAX_DIMENSION):
                        return False
                    # Teto de saida: pior caso RGBA 4 bytes/pixel +
                    # filtro por linha; decompressobj com max_length
                    # nao estoura memoria com zip-bomb de pixels.
                    cap = height * (1 + width * 4) + AVATAR_PNG_DECODED_SLACK_BYTES
                    try:
                        out = _zlib.decompressobj().decompress(bytes(idat), cap + 1)
                    except _zlib.error:
                        return False
                    return 0 < len(out) <= cap
            return False
        if kind in ('jpeg', 'jpg'):
            pos, seen_sof = 2, False
            while pos + 4 <= len(raw):
                if raw[pos] != 0xFF:
                    return False
                marker = raw[pos + 1]
                if marker == 0xDA:  # SOS: precisa de scan com dados ate o EOI
                    scan = raw[pos + 2:]
                    return seen_sof and len(scan) > 2 and b'\xff\xd9' in scan
                if marker in (0xD8, 0x01) or 0xD0 <= marker <= 0xD7:
                    pos += 2
                    continue
                length = int.from_bytes(raw[pos + 2:pos + 4], 'big')
                if length < 2 or pos + 2 + length > len(raw):
                    return False
                if marker in (0xC0, 0xC1, 0xC2, 0xC3, 0xC5, 0xC6, 0xC7,
                              0xC9, 0xCA, 0xCB, 0xCD, 0xCE, 0xCF):
                    seen_sof = True
                pos += 2 + length
            return False
        if kind == 'webp':
            pos, seen_image = 12, False
            while pos + 8 <= len(raw):
                chunk_type = raw[pos:pos + 4]
                size = int.from_bytes(raw[pos + 4:pos + 8], 'little')
                end = pos + 8 + size + (size % 2)
                if end > len(raw):
                    return False
                if chunk_type in (b'VP8 ', b'VP8L', b'ANMF') and size > 0:
                    seen_image = True
                pos = end
            return seen_image and pos == len(raw)
    except (IndexError, ValueError):
        return False
    return False


def _avatar_thumbnail(kind: str, raw: bytes):
    """Beta 228 (300#121/500#232): decodifica os pixels de verdade com
    Pillow e devolve a miniatura (maior lado 512) reencodada no mesmo
    formato, ou None se a imagem nao decodifica (arquivo truncado ou
    lixo estruturalmente plausivel vira avatar quebrado/polyglot).
    A reencodacao tambem derruba EXIF/metadado por construcao.
    Sem Pillow instalado, devolve raw intacto: a validacao estrutural
    das Betas 72/109/136 segue valendo como rede de seguranca."""
    try:
        from PIL import Image
    except ImportError:
        return raw
    try:
        import io as _io
        img = Image.open(_io.BytesIO(raw))
        # Teto de dimensao pelo cabecalho ANTES de decodificar pixels
        # (bomba de descompressao: 4096x4096x4 = 64 MiB no maximo).
        if img.width > AVATAR_MAX_DIMENSION or img.height > AVATAR_MAX_DIMENSION:
            return None
        img.load()  # decodifica de verdade: truncado/lixo estoura aqui
        img.thumbnail((AVATAR_THUMBNAIL_MAX_DIMENSION,
                       AVATAR_THUMBNAIL_MAX_DIMENSION))
        out = _io.BytesIO()
        if kind == 'png':
            if img.mode == 'P':
                img = img.convert('RGBA' if 'transparency' in img.info else 'RGB')
            img.save(out, 'PNG', optimize=True)
        elif kind == 'webp':
            if img.mode not in ('RGB', 'RGBA'):
                img = img.convert('RGBA')
            img.save(out, 'WEBP', quality=88)
        else:  # jpeg/jpg: fundo branco p/ quem tem alfa, sem EXIF
            if img.mode == 'RGB':
                pass
            elif img.mode in ('RGBA', 'LA', 'P'):
                rgba = img.convert('RGBA')
                fundo = Image.new('RGBA', rgba.size, (255, 255, 255, 255))
                img = Image.alpha_composite(fundo, rgba).convert('RGB')
            else:
                img = img.convert('RGB')
            img.save(out, 'JPEG', quality=88)
        return out.getvalue() or None
    except Exception:
        return None


@user_bp.route('/profile/avatar', methods=['POST'])
@rate_limit(max_requests=PROFILE_AVATAR_RATE_LIMIT, window_seconds=PROFILE_RATE_WINDOW_SECONDS)
def update_avatar():
    """Grava ou apaga a foto de perfil da propria conta. Acesso: logado (so a propria conta)."""
    data = _json_dict(request.get_json(silent=True))  # Beta 96: corpo nao-objeto nao e 500
    username = session.get('username') or ''
    avatar = data.get('avatar', '')
    if avatar == '':
        if not username:
            return jsonify({"error": "Não autenticado."}), 401
        with get_db() as conn:
            conn.execute("UPDATE users SET avatar = '', avatar_hash = '' WHERE CAST(username AS TEXT) = ?", (username,))  # Beta 305: hash junto da foto
        return jsonify({"success": True, "avatar": ""})
    if not username:
        return jsonify({"error": "Não autenticado."}), 401  # Beta 96: antes de processar imagem
    avatar = ''.join(avatar.split()) if isinstance(avatar, str) else avatar
    match = re.fullmatch(r'data:image/(png|jpe?g|webp);base64,([A-Za-z0-9+/=]+)', avatar) if isinstance(avatar, str) else None
    valid_image = False
    if match and len(avatar) <= AVATAR_MAX_DATA_URL_LENGTH:
        try:
            raw = base64.b64decode(match.group(2), validate=True)
        except (binascii.Error, ValueError):
            raw = b''
        kind = match.group(1)
        valid_image = (
            (kind == 'png' and raw.startswith(b'\x89PNG\r\n\x1a\n')) or
            (kind in ('jpeg', 'jpg') and raw.startswith(b'\xff\xd8\xff')) or
            (kind == 'webp' and len(raw) >= 12 and raw[:4] == b'RIFF' and raw[8:12] == b'WEBP')
        ) and 0 < len(raw) <= AVATAR_MAX_RAW_BYTES
        if valid_image:
            # Beta 72: dimensões reais com teto 4096x4096 e EXIF removido
            # do JPEG; o data URL gravado é o da imagem já limpa.
            dimensions = _avatar_dimensions(kind, raw)
            valid_image = bool(dimensions) and 1 <= dimensions[0] <= AVATAR_MAX_DIMENSION \
                and 1 <= dimensions[1] <= AVATAR_MAX_DIMENSION \
                and _avatar_structure_ok(kind, raw)  # Beta 109 (300#121)
            if valid_image and kind in ('jpeg', 'jpg'):
                raw = _strip_jpeg_exif(raw)
            elif valid_image and kind == 'png':
                raw = _strip_png_metadata(raw)  # Beta 87 (C4): eXIf/tEXt também vazavam GPS
            elif valid_image and kind == 'webp':
                raw = _strip_webp_metadata(raw)  # Beta 87 (C4): EXIF/XMP do WebP idem
            if valid_image and not raw:
                valid_image = False  # Beta 109: strip recusou (truncado)
            if valid_image:
                # Beta 228 (300#121/500#232): decodificacao real dos
                # pixels + miniatura 512 — o que vai p/ o banco e a
                # miniatura reencodada (sem EXIF, ~100x menor em listas).
                raw = _avatar_thumbnail(kind, raw)
                if not raw:
                    valid_image = False  # nao decodifica: avatar invalido
            if valid_image:
                avatar = (f"data:image/{kind};base64,"
                          + base64.b64encode(raw).decode('ascii'))
    if not username or not valid_image:
        return jsonify({"error": "Imagem inválida ou muito grande (máximo 1MB)."}), 400

    with get_db() as conn:
        cursor = conn.cursor()
        # Beta 305: grava o hash junto (mesmo digest do _avatar_fields
        # sobre o texto saneado; aqui a foto ja e data URL ASCII limpa).
        _avatar_hash = hashlib.sha256(avatar.encode('utf-8', 'replace')).hexdigest()[:16] if avatar else ''
        cursor.execute("UPDATE users SET avatar = ?, avatar_hash = ? WHERE CAST(username AS TEXT) = ?", (avatar, _avatar_hash, username))  # Beta 96: match exato
        if cursor.rowcount != 1:
            return jsonify({"error": "Conta não encontrada."}), 404

    return jsonify({"success": True, "avatar": avatar})

@user_bp.route('/profile/name', methods=['POST'])
@rate_limit(max_requests=PROFILE_NAME_RATE_LIMIT, window_seconds=PROFILE_RATE_WINDOW_SECONDS)
def update_profile_name():
    """Troca o nome de exibicao (trocas seguintes cobram moedas). Acesso: logado (so a propria
    conta).
    """
    username = session.get('username')
    data = _json_dict(request.get_json(silent=True))  # Beta 96: corpo nao-objeto nao e 500
    # Beta 98: nome não-texto é recusado (antes "['x']" virava o nome de
    # exibição — e ainda cobrava 100 moedas na troca seguinte).
    if 'display_name' in data and not isinstance(data.get('display_name'), str):
        return jsonify({"error": "O nome de perfil deve ter entre 1 e 30 caracteres."}), 400
    # NFC: nome decomposto (NFD, macOS/iOS) é o mesmo nome — sem isto,
    # a forma decomposta furava a anti-impersonação abaixo e gravava
    # um nome visualmente igual ao username de outra conta.
    display_name = unicodedata.normalize('NFC', _text_field(data.get('display_name', '')).strip())
    if not username:
        return jsonify({"error": "Não autenticado."}), 401
    # Beta 120: name_has_unsafe_chars cobre Cf inteira (U+2060, U+061C,
    # bidi, zero-width), variation selectors e zalgo — antes só uma
    # lista parcial de invisíveis era recusada.
    if not display_name or len(display_name) > PROFILE_DISPLAY_NAME_MAX_LENGTH or any(ord(char) < PROFILE_TEXT_CONTROL_CHAR_LIMIT for char in display_name) or name_has_unsafe_chars(display_name):
        return jsonify({"error": "O nome de perfil deve ter entre 1 e 30 caracteres."}), 400
    # Beta 87 (C7): mesmos reservados do cadastro + não pode ser o
    # username de OUTRA conta (impersonation visual em perfil/busca/ranking).
    # Beta 120: comparação pelo esqueleto confusável — homóglifo de
    # reservado/ADMIN_USERS ('аdmin' cirílico, 'ａｄｍｉｎ' largura
    # cheia) também é recusado; nome em outro alfabeto sem colisão
    # continua válido.
    # Beta 137 (300#152): regra unica de nome reservado.
    skeleton_name = confusable_skeleton(display_name)
    # Ciclo 11: a recusa de reservado desceu p/ dentro da transacao
    # (abaixo): conta antiga com nome que virou reservado (ex.:
    # 'suporte') reenviando o nome atual nao quebra; trocar PARA
    # reservado segue 400. Mescla Beta 344: a conferencia de dentro
    # usa staff_reserved_names (dono+equipe, Integracao 1 B2), nao
    # so ADMIN_USERS -- sem a pre-recusa da 343, que quebraria o
    # reenvio do display legado.

    with get_db() as conn:
        conn.execute("BEGIN IMMEDIATE")
        user = conn.execute(
            "SELECT display_name, display_name_changes, coins FROM users WHERE CAST(username AS TEXT) = ?",
            (username,)
        ).fetchone()
        if not user:
            return jsonify({"error": "Conta não encontrada."}), 404
        # Beta 120: reenviar o nome atual não é troca — não cai na
        # regra nova de colisão (nome legado segue como está).
        _current_display = unicodedata.normalize(
            'NFC', _as_text(user['display_name']) or username)
        # Integracao 1 (B2) + Ciclo 11: display igual ao dono ou a
        # funcionario (qualquer cargo, inclusive support/readonly)
        # impersona a equipe no chat/clube, mesmo sem conta de
        # jogador com esse nick. Dentro da trava: funcionario
        # criado no meio da troca tambem barra. Reenviar o display
        # atual (pelo esqueleto, Ciclo 11) ou o proprio nick segue
        # valendo (nome legado nao e punido retroativamente).
        if skeleton_name != confusable_skeleton(_current_display) and \
                skeleton_name != confusable_skeleton(username) and \
                is_reserved_name(display_name, staff_reserved_names(conn)):
            return jsonify({"error": "Esse nome não pode ser usado."}), 400
        # Beta 87 (C7): nome igual ao username de outra conta é recusado.
        # Beta 99: COLLATE NOCASE só dobra ASCII; casefold em Python pega
        # 'MARIAÉ' vs conta 'mariaé' (impersonação visual).
        # Beta 120: esqueleto confusável pega também o homóglifo
        # ('mаria' com 'а' cirílico vs conta 'maria').
        # Ciclo 9 (latencia): candidatos pelo indice de esqueleto +
        # fallback NULL, reverificados em Python nas duas passadas
        # de sempre (username antes de display: mensagens
        # distintas) — sem fetchall de todos os outros dentro do
        # BEGIN IMMEDIATE. Reenviar o nome atual nem consulta.
        _others = conn.execute(
            "SELECT username, display_name FROM users "
            "WHERE CAST(username AS TEXT) <> ? "
            "AND (username_skeleton = ? OR display_skeleton = ? "
            "OR username_skeleton IS NULL "
            "OR display_skeleton IS NULL)",
            (username, skeleton_name, skeleton_name)).fetchall() \
            if display_name != _current_display else []
        if display_name != _current_display and any(
                confusable_skeleton(_as_text(r['username'])) == skeleton_name
                for r in _others):
            return jsonify({"error": "Esse nome já é o usuário de outra conta."}), 400
        # Beta 117: display name duplicado de outra conta tambem impersona.
        if display_name != _current_display and any(
                confusable_skeleton(_as_text(r['display_name'])) == skeleton_name
                for r in _others if _as_text(r['display_name'])):
            return jsonify({"error": "Esse nome já está em uso por outra conta."}), 400

        current_name = unicodedata.normalize('NFC', _as_text(user['display_name']) or username)  # Beta 99: BLOB não cobra troca para o mesmo nome; NFC idem p/ nome gravado decomposto
        # Beta 141 (500#322): contador ilegível/negativo/bool/BLOB
        # podre cobra (fail-closed); o UPDATE grava o saneado + 1.
        changes = _display_name_changes_sane(user['display_name_changes'])
        if display_name == current_name:
            return jsonify({
                "success": True,
                "display_name": current_name,
                "display_name_changes": changes,
                "coins": _safe_int(user['coins']),  # Beta 72
                "charged": 0
            })

        charged = 0 if changes == 0 else PROFILE_NAME_CHANGE_COST_COINS
        # Rodada 350: vale troca de nome cobre a cobranca (so gasta
        # carga quando a troca custaria; primeira gratis nao gasta).
        _used_name_voucher = False
        if charged and consume_charge(conn, username,
                                      'util_name_voucher'):
            charged = 0
            _used_name_voucher = True
        if _safe_int(user['coins']) < charged:  # Beta 72: coins NULL/texto
            return jsonify({"error": "São necessárias 100 moedas para alterar o nome novamente."}), 400

        # Beta 64 (bug profundo): o débito ia sem guarda de saldo nem
        # rowcount. No PostgreSQL, um gasto concorrente com trava por
        # escopo (a compra) podia zerar o saldo entre a leitura acima e
        # este UPDATE — o nome trocava e o saldo ia a negativo. Agora o
        # UPDATE só vale com saldo (coins >= ?) e a troca só acontece com
        # o débito reivindicado (rowcount == 1).
        # Beta 82: COALESCE na guarda e no débito — com coins NULL a
        # guarda `coins >= 0` virava NULL (falso) e até a troca grátis
        # (charged=0) era recusada com erro de saldo.
        charged_name = conn.execute(
            # Ciclo 9: display_skeleton gravado no mesmo UPDATE.
            "UPDATE users SET display_name = ?, display_skeleton = ?, display_name_changes = ?, coins = COALESCE(CAST(coins AS INTEGER), 0) - ? WHERE CAST(username AS TEXT) = ? AND COALESCE(CAST(coins AS INTEGER), 0) >= ?",
            (display_name, skeleton_name, changes + 1, charged, username, charged)
        )
        if charged_name.rowcount != 1:
            conn.rollback()
            return jsonify({"error": "São necessárias 100 moedas para alterar o nome novamente."}), 400
        remaining_coins = _stored_coins(conn, username, _safe_int(user['coins']) - charged)  # Beta 109 (300#132)
        if charged:
            _record_ledger(conn, username, 'camarcoins', -charged,
                           remaining_coins, 'name_change',
                           detail='Troca de nome de exibição')
    return jsonify({
        "success": True,
        "display_name": display_name,
        "display_name_changes": changes + 1,
        "coins": remaining_coins,
        "charged": charged,
        "used_name_voucher": _used_name_voucher
    })

@user_bp.route('/profile/bio', methods=['POST'])
@rate_limit(max_requests=PROFILE_BIO_RATE_LIMIT, window_seconds=PROFILE_RATE_WINDOW_SECONDS)
def update_profile_bio():
    """Grava a bio curta do proprio perfil. Acesso: logado (so a propria conta)."""
    username = session.get('username')
    data = _json_dict(request.get_json(silent=True))  # Beta 96: corpo nao-objeto nao e 500
    # Beta 98: bio não-texto é recusada em vez de gravar a repr do JSON.
    if 'bio' in data and not isinstance(data.get('bio'), str):
        return jsonify({"error": "A bio deve ter no máximo 30 caracteres."}), 400
    # Beta 121: NFC como no nome (bio decomposta do iOS/macOS é a
    # mesma bio; sem isto o excesso de marcas combinantes do
    # name_has_unsafe_chars recusaria bio acentuada legítima).
    bio = unicodedata.normalize('NFC', _text_field(data.get('bio', '')).strip())
    if not username:
        return jsonify({"error": "Não autenticado."}), 401
    # Beta 121: mesma regra do nome de exibição (Cf inteira, variation
    # selectors, zalgo) — a lista manual antiga deixava passar U+2060,
    # U+061C e variation selectors na bio.
    if len(bio) > BIO_LONG_MAX or any(ord(char) < PROFILE_TEXT_CONTROL_CHAR_LIMIT for char in bio) or name_has_unsafe_chars(bio):
        return jsonify({"error": "A bio deve ter no máximo 30 caracteres."}), 400
    # Beta 136 (500#323): bio nao e vitrine de link/phishing.
    # Ciclo 12 (adversarial P3): TLD curto de mensageiro/encurtador
    # (t.me, bit.ly) e dominio espacado ("exemplo . com") tambem.
    # Espaco ANTES do ponto e o sinal: fim de frase ("Jogo xadrez.
    # Com amigos") segue livre, sem falso-positivo.
    # Ciclo 13 (adversarial P3): ponto Unicode (U+3002/U+2024/
    # U+FF0E/U+FF61) e largura cheia (NFKC) nao furam; espaco
    # DEPOIS do ponto so nos hosts curtos conhecidos ('t. me'),
    # p/ fim de frase ('exemplo. com amigos') seguir livre.
    # Ciclo 14 (adversarial P3): TLD fora da lista de 12
    # (exemplo.site, golpe.app, is.gd, rb.gy...), homoglifo/
    # acento no host (t.m<cirilico>, exemplo.c<cirilico>m,
    # t.me com acento) e ponto medio (U+00B7/U+22C5) furavam.
    # A checagem (nunca a bio gravada) dobra pelo esqueleto
    # confusavel (NFKC + homoglifo) sem acento e normaliza o
    # ponto medio; host.ponto SEM espaco aceita qualquer TLD
    # de 2+ letras (lista nunca fecha os ~1500 TLDs), mas o
    # dominio ESPACADO segue so com TLD conhecido (ampliado),
    # senao frase com ponto espacado ('capivara fa . bora')
    # viraria falso-positivo. Fim de frase com ponto+espaco
    # segue livre, como sempre.
    _bio_check = confusable_skeleton(bio)
    _bio_check = unicodedata.normalize('NFC', ''.join(
        _ch for _ch in unicodedata.normalize('NFKD', _bio_check)
        if unicodedata.category(_ch) != 'Mn'))
    for _dot in ('\u3002', '\u2024', '\uff0e', '\uff61',
                 '\u00b7', '\u22c5'):
        _bio_check = _bio_check.replace(_dot, '.')
    if re.search(r'(https?://|www\.|\b[a-z0-9-]+\.[a-z]{2,}\b|\b[a-z0-9-]+\s+\.\s*(com|net|org|io|br|gg|me|ly|xyz|top|click|link|site|app|online|co|info|dev|club|live|gd|gy|id|vip|pro|fun|store|tech|web|chat|play|bet)\b|\b(t|wa|bit|discord|telegram)\.\s+(me|ly|gg)\b)', _bio_check):
        return jsonify({"error": "A bio não pode conter links."}), 400

    with get_db() as conn:
        # Rodada 350: bio estendida (120) so com a utilidade; sem
        # ela o teto segue 30. Bio longa ja gravada nao e apagada
        # (utilidade e permanente; reset limpa junto do perfil).
        if len(bio) > PROFILE_BIO_MAX_LENGTH:
            _inv = conn.execute(
                "SELECT inventory FROM users WHERE CAST(username AS TEXT) = ?",
                (username,)).fetchone()
            if not _inv or 'util_bio_long' not in parse_inventory(
                    _inv['inventory']):
                return jsonify({"error": "A bio deve ter no máximo 30 caracteres."}), 400
        cursor = conn.execute("UPDATE users SET bio = ? WHERE CAST(username AS TEXT) = ?", (bio, username))
        if cursor.rowcount != 1:
            return jsonify({"error": "Conta não encontrada."}), 404
    return jsonify({"success": True, "bio": bio})

@user_bp.route('/profile/settings', methods=['POST'])
@rate_limit(max_requests=PROFILE_SETTINGS_RATE_LIMIT, window_seconds=PROFILE_RATE_WINDOW_SECONDS)
def profile_settings():
    """Grava preferencias do perfil (daltonismo, animacao, musica, selo). Acesso: logado (so a
    propria conta).
    """
    data = _json_dict(request.get_json(silent=True))  # Beta 96: corpo nao-objeto nao e 500
    username = session.get('username')
    if not username:
        return jsonify({"error": "Não autenticado."}), 401

    updates = {}
    for field in ('colorblind_mode', 'skip_animation', 'confirm_moves', 'show_seal', 'show_opponent_piece_skin'):
        if field in data:
            if not isinstance(data[field], bool):
                return jsonify({"error": "Configuração inválida."}), 400
            updates[field] = 1 if data[field] else 0
    # Beta 358: bgm_choice volta a ser gravado (trilha gratis;
    # coluna nunca foi dropada). Cliente antigo sem o campo nao
    # muda nada; valor fora de 1..7 e recusado.
    if 'bgm_choice' in data:
        bgm = parse_bounded_integer(data.get('bgm_choice'),
                                    PROFILE_BGM_MIN, PROFILE_BGM_MAX)
        if bgm is None:
            return jsonify({"error": "Opção de música inválida."}), 400
        updates['bgm_choice'] = bgm
    if not updates:
        return jsonify({"error": "Nenhuma configuração enviada."}), 400
    # Beta 128 (500#324/300#148): campo desconhecido (typo) junto de
    # válido era ignorado com sucesso falso; rejeita antes de gravar.
    # As colunas do UPDATE vêm só desta whitelist fixa, nunca do cliente.
    # Ciclo 3 (caça nova 1): o front manda username junto em 4 toggles
    # e o 400 silencioso fazia a preferencia nunca salvar. Aceita e
    # IGNORA (a conta e a da sessao; username de outro nao muda nada).
    if set(data) - {'colorblind_mode', 'skip_animation', 'confirm_moves',
                    'show_seal', 'show_opponent_piece_skin', 'bgm_choice',
                    'username'}:
        return jsonify({"error": "Configuração inválida."}), 400

    with get_db() as conn:
        if updates:
            assignments = ', '.join(f'{field} = ?' for field in updates)
            updated = conn.execute(f"UPDATE users SET {assignments} WHERE CAST(username AS TEXT) = ?",
                         (*updates.values(), username))
            if updated.rowcount < 1:
                return jsonify({"error": "Conta não encontrada."}), 404
        row = conn.execute(
            "SELECT colorblind_mode, skip_animation, bgm_choice, confirm_moves, show_seal, show_opponent_piece_skin FROM users WHERE CAST(username AS TEXT) = ?",
            (username,)).fetchone()
    if not row:
        return jsonify({"error": "Conta não encontrada."}), 404
    return jsonify({
        "success": True,
        "colorblind_mode": bool(_safe_int(row['colorblind_mode'], 0)),  # Beta 90: espelha /auth/me (Beta 89)
        "skip_animation": bool(_safe_int(row['skip_animation'], 0)),  # Beta 90
        "bgm_choice": max(PROFILE_BGM_MIN, min(PROFILE_BGM_MAX, _safe_int(row['bgm_choice'], PROFILE_BGM_MIN) or PROFILE_BGM_MIN)),  # Beta 358: texto nao vaza cru
        "confirm_moves": bool(_safe_int(row['confirm_moves'], 0)),  # Beta 90
        "show_seal": bool(_safe_int(row['show_seal'], 0)),  # Beta 90
        "show_opponent_piece_skin": row['show_opponent_piece_skin'] is None or _safe_int(row['show_opponent_piece_skin'], 1) != 0,
    })

@user_bp.route('/profile/equip', methods=['POST'])
@rate_limit(max_requests=PROFILE_EQUIP_RATE_LIMIT, window_seconds=PROFILE_RATE_WINDOW_SECONDS)
def profile_equip():
    """Equipa ou desequipa item cosmetico do inventario. Acesso: logado dono do item."""
    data = _json_dict(request.get_json(silent=True))  # Beta 96: corpo nao-objeto nao e 500
    username = session.get('username')
    item_id = _text_field(data.get('item', '')).strip()

    if not username:
        return jsonify({"error": "Usuário inválido."}), 400

    with get_db() as conn:
        # Beta 87 (C5): trava por usuário + guarda pelo inventário lido —
        # antes, equip concorrente com reset gravava item não possuído.
        conn.execute("BEGIN IMMEDIATE")
        begin_scoped_transaction(conn, f"user:{username}")
        user = conn.execute("SELECT inventory, active_frame, active_banner, active_piece_skin, active_name_effect FROM users WHERE CAST(username AS TEXT) = ?", (username,)).fetchone()
        if not user:
            return jsonify({"error": "Conta não encontrada."}), 404

        inventory_items = parse_inventory(user['inventory'])
        current_frame = _as_text(user['active_frame'])  # Beta 95: BLOB no jsonify
        current_banner = _as_text(user['active_banner'])
        current_piece_skin = _as_text(user['active_piece_skin'])
        # Rodada 350: slot de nome so vale allowlist + posse.
        current_name_effect = _as_text(user['active_name_effect'])
        if (current_name_effect not in NAME_EFFECT_ITEMS
                or current_name_effect not in inventory_items):
            current_name_effect = ''

        if not item_id:
            slot = _text_field(data.get('slot', '')).strip()
            columns = {'frame': 'active_frame', 'banner': 'active_banner', 'skin': 'active_piece_skin', 'name': 'active_name_effect'}
            if slot not in columns:
                return jsonify({"error": "Informe qual item deseja desequipar."}), 400
            # Beta 93: inventory NULL nunca casava `inventory = '[]'` (NULL =
            # NULL é NULL) — desequipar ficava impossível para sempre (409).
            unequipped = conn.execute(f"UPDATE users SET {columns[slot]} = '' WHERE CAST(username AS TEXT) = ? AND COALESCE(CAST(inventory AS TEXT), '') = COALESCE(?, '')", (username, _as_text(user['inventory'])))  # inventário BLOB: guarda em CAST e parâmetro decodificado
            if unequipped.rowcount != 1:
                return jsonify({"error": "Seu inventário mudou; tente de novo."}), 409
            if slot == 'frame': current_frame = ''
            elif slot == 'banner': current_banner = ''
            elif slot == 'skin': current_piece_skin = ''
            else: current_name_effect = ''
            return jsonify({"success": True, "active_frame": current_frame, "active_banner": current_banner, "active_piece_skin": current_piece_skin, "active_name_effect": current_name_effect})

        if item_id not in inventory_items or (item_id not in SHOP_ITEMS and item_id not in MISSION_ITEMS and item_id not in PENTACOIN_ITEMS):
            return jsonify({"error": "Você ainda não possui este item."}), 400

        equip_column = {'frame_': 'active_frame', 'banner_': 'active_banner', 'skin_': 'active_piece_skin', 'name_': 'active_name_effect'}
        equip_prefix = next((prefix for prefix in equip_column if item_id.startswith(prefix)), None)
        if equip_prefix is None or (equip_prefix == 'name_'
                                    and item_id not in NAME_EFFECT_ITEMS):
            return jsonify({"error": "Item não equipável."}), 400
        # Beta 93: mesma guarda COALESCE do desequipar (inventory NULL casava).
        equipped = conn.execute(
            f"UPDATE users SET {equip_column[equip_prefix]} = ? WHERE CAST(username AS TEXT) = ? AND COALESCE(CAST(inventory AS TEXT), '') = COALESCE(?, '')",
            (item_id, username, _as_text(user['inventory'])))  # idem: parâmetro decodificado
        if equipped.rowcount != 1:
            return jsonify({"error": "Seu inventário mudou; tente de novo."}), 409
        if equip_prefix == 'frame_':
            current_frame = item_id
        elif equip_prefix == 'banner_':
            current_banner = item_id
        elif equip_prefix == 'skin_':
            current_piece_skin = item_id
        else:
            current_name_effect = item_id

    return jsonify({"success": True, "active_frame": current_frame, "active_banner": current_banner, "active_piece_skin": current_piece_skin, "active_name_effect": current_name_effect})

@user_bp.route('/account/reset', methods=['POST'])
@rate_limit(max_requests=5, window_seconds=300)
def reset_account():
    """Reinicia o progresso da propria conta mantendo o login. Acesso: logado, com confirmacao
    explicita e senha ou autenticacao fresca.
    """
    data = _json_dict(request.get_json(silent=True))  # Beta 96: corpo nao-objeto nao e 500
    username = session.get('username') or ''
    if not username or data.get('confirmation') != 'RESET_ACCOUNT':
        return jsonify({"error": "Confirmação de reinício inválida."}), 400

    with get_db() as conn:
        conn.execute("BEGIN IMMEDIATE")
        # Beta 72: reset também toma a trava user:{username} (a mesma da
        # compra/resgate/presente), sempre DEPOIS da global — ordem fixa,
        # sem ciclo: compra/resgate só tomam a de usuário e nunca pedem a
        # global. Antes, no PostgreSQL, uma compra concorrente ao reset
        # podia gravar inventário/saldo sobre a conta já reiniciada.
        begin_scoped_transaction(conn, f"user:{username}")
        user = conn.execute("SELECT password, google_sub, coins, auth_version FROM users WHERE CAST(username AS TEXT) = ?", (username,)).fetchone()  # Beta 121: auth_version p/ revogação saneada
        if not user:
            return jsonify({"error": "Conta não encontrada."}), 404
        # Juiz 2 (10): crianca desvincula Google so com PIN do
        # responsavel.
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
        if not google_sub_sane(user['google_sub']):  # Beta 133 (500#327)
            supplied = data.get('password', '')
            stored = _as_text(user['password'])  # Beta 95: senha em BLOB decodifica (500 no reset)
            _v, _r, _exp = verify_password(stored, supplied) if isinstance(supplied, str) and _utf8_ok(supplied) else (False, False, False)
            if not _exp and isinstance(supplied, str) and _utf8_ok(supplied):
                check_password_limited(DUMMY_PASSWORD_HASH, supplied)  # Beta 136: tempo igual
            valid = _v
            if not valid:
                return jsonify({"error": "Digite sua senha para reiniciar a conta."}), 403
        else:
            # Beta 87 (C3): conta Google também prova frescor — sessão só
            # restaurada pelo remember-token (sem auth_time) não apaga/
            # reinicia conta com cookie vazado. Mesma regra do vínculo
            # Google da Beta 72 (10 min).
            auth_time = session.get('auth_time')
            if isinstance(auth_time, bool) or not isinstance(auth_time, (int, float)) or not (0 <= time.time() - auth_time <= 600):  # Beta 117: futuro nao e fresco
                return jsonify({"error": "Entre de novo com sua conta para reiniciar a conta."}), 403
        # Beta 120 (anti-farm doar/presentear + reset): repor as moedas
        # até 100 a cada reset cunhava 100 por ciclo (doa tudo ao cofre
        # ou presenteia a alt, reseta, repete). A reposição (top-up)
        # agora vale 1x por 24 h; dentro da janela o saldo fica
        # MIN(coins, 100), sem ganhar nada. O instante fica em
        # server_state (chave por usuário, sem migração de schema) e
        # sobrevive ao reset — apagar a marca rearmaria o farm. Reset
        # com saldo >= 100 não consome a janela (nada foi reposto).
        # Marca ilegível ou no futuro distante é fail-closed, mas é
        # regravada para agora: o bloqueio expira em 24 h, não é eterno.
        # Beta 131 (500#325): presente pendente enviado e cancelado
        # com estorno ao proprio remetente, somado ANTES do
        # teto/top-up abaixo (sem farm de reposicao).
        _sent_gift_refund, _sent_gift_refund_penta = _cancel_pending_gifts_sent_by(conn, username)
        if _sent_gift_refund_penta:
            # Pentacoin nao tem top-up/teto de reset: credita direto.
            conn.execute(
                "UPDATE users SET pentacoins = CASE WHEN COALESCE(CAST(pentacoins AS INTEGER), 0) > 2147483647 - ? THEN 2147483647 ELSE COALESCE(CAST(pentacoins AS INTEGER), 0) + ? END "
                "WHERE CAST(username AS TEXT) = ?",
                (_sent_gift_refund_penta, _sent_gift_refund_penta, username))
        _current_coins = _safe_int(user['coins']) + _sent_gift_refund
        reset_coins = min(_current_coins, 100)
        if _current_coins < 100:
            _topup_key = f"reset_topup:{username.casefold()}"
            _topup_row = conn.execute(
                "SELECT value FROM server_state WHERE key = ?",
                (_topup_key,)).fetchone()
            _now_ts = time.time()
            _last_topup = None
            if _topup_row:
                try:
                    _last_topup = float(_as_text(_topup_row['value']))
                except (TypeError, ValueError, OverflowError):
                    _last_topup = None
                if _last_topup is not None and not (
                        _last_topup == _last_topup
                        and abs(_last_topup) != float('inf')):
                    _last_topup = None
            _stamp_topup = None
            if not _topup_row or (_last_topup is not None
                                  and _now_ts - _last_topup >= 24 * 3600):
                reset_coins = 100
                _stamp_topup = _now_ts
            elif _last_topup is None or _last_topup > _now_ts + 300:
                _stamp_topup = _now_ts  # cura a marca, sem liberar o top-up
            if _stamp_topup is not None:
                conn.execute(
                    "INSERT INTO server_state (key, value) VALUES (?, ?) "
                    "ON CONFLICT(key) DO UPDATE SET value = excluded.value",
                    (_topup_key, repr(_stamp_topup)))
        # Beta 151 (500#81): is_admin NAO zera no reset — admin e
        # concessao do dono gravada na coluna (ADMIN_USERS nao
        # devolve mais); zerar aqui trancaria o dono fora ao
        # reiniciar a propria conta. Revogar e is_admin=0 no banco.
        conn.execute("UPDATE users SET coins = ?, rating = 400, promo_count = 0, display_name = username, display_skeleton = username_skeleton, display_name_changes = 0, inventory = '[]', calibrated = 1, calibration_games = 0, avatar = '', avatar_hash = '', bio = '', active_frame = '', active_banner = '', active_piece_skin = '', active_name_effect = '', util_status_text = '', util_title_text = '', util_profile_bg = '', util_notebook = '', util_vault_coins = 0, recovery_code_hash = NULL, recovery_code_created_at = 0, calib1_results = '[]', calib_base_rating = 0, calib2_games = 0, auth_version = ? WHERE CAST(username AS TEXT) = ?", (reset_coins, next_auth_version(user['auth_version']), username))  # Beta 305: hash da foto zera junto  # Beta 121: saneada+1 em Python ('lixo'/gigante não revogava sessão); Beta 120: coins calculado acima
        # Beta 72: líder que reinicia NÃO volta ao clube no boot. A
        # liderança passa ao próximo na sucessão (vice -> colíder -> mais
        # antigo); líder único apaga o clube. Antes o reset só removia
        # a participação e a cura do boot reinseria o líder em
        # club_members.
        # Beta 141 (500#326): sucessão extraída para helper, reusada
        # no delete (ver _succeed_or_delete_led_clubs).
        club_ids = [r['club_id'] for r in conn.execute(
            "SELECT club_id FROM club_members WHERE CAST(username AS TEXT) = ?", (username,)).fetchall()]
        for club_id in _succeed_or_delete_led_clubs(conn, username):
            if club_id not in club_ids:
                club_ids.append(club_id)
        # Beta 72: referências nas tabelas novas de clube (actor, sender
        # de guerra, inviter, created_by, banned_by, founder/destaque...).
        _purge_club_references(conn, username)
        # Beta 61 (bug profundo): study_solved faltava aqui — as linhas
        # sobreviviam ao reset e o próximo /studies/progress recalculava
        # as missões de Estudos/gambitos a partir delas, completando de
        # novo missões já resgatadas (moedas duplicadas a cada reset).
        # club_messages/club_challenges/game_chat idem: reset apaga a
        # participação em clubes, mas mensagens, desafios abertos e
        # recados de partida do usuário ficavam para trás.
        _purge_account_tables(conn, username)
        _purge_account_residue(conn, username)  # Ciclo 3 (P3)
        # Beta 349: o reset apaga o titulo, mas games fica. Marca o
        # instante: vitoria limpa anterior nao conta mais p/ selo
        # (progresso/concessao/backfill leem em core/seals.py), senao
        # o titulo antigo ressuscitava na proxima vitoria/boot.
        _reset_ts = time.time()
        conn.execute(
            "INSERT INTO server_state (key, value) VALUES (?, ?) "
            "ON CONFLICT(key) DO UPDATE SET value = excluded.value",
            (f"seal_reset:{username.casefold()}",
             time.strftime('%Y-%m-%d %H:%M:%S', time.gmtime(_reset_ts))
             + f".{int((_reset_ts % 1) * 1000000):06d}"))
        # Beta 115: anti-farm de Estudos/Gambitos — study_solved e as
        # missoes de estudo/gambito SOBREVIVEM ao reset (como o promo de
        # uso limitado abaixo). Apagar os dois rearmava 3.435 moedas por
        # ciclo: autodeclarar IDs, resgatar, transferir, resetar, repetir.
        # As demais missoes apagam e precisam ser rejogadas.
        _study_mission_ids = [m.id for m in MISSION_DEFINITIONS
                              if m.event_key.startswith(('study', 'gambit'))]
        _marks = sql_placeholders(len(_study_mission_ids)) or "''"
        conn.execute(
            f"DELETE FROM missions WHERE CAST(username AS TEXT) = ? AND mission_id NOT IN ({_marks})",
            (username, *_study_mission_ids))
        # Códigos de uso limitado (max_global_uses) guardam o resgate, anonimizado, para o limite global valer mesmo após excluir a conta.
        # Beta 151 (500#134): linhas de promo escassa/ADM vivem pela
        # chave-hash; a lista vem de constants p/ nao divergir.
        limited_codes = limited_promo_storage_keys()
        marks = sql_placeholders(len(limited_codes)) or "''"
        # Beta 116 (S9): CAST casa username/code em BLOB.
        conn.execute(f"DELETE FROM promo_redemptions WHERE CAST(username AS TEXT) = ? AND CAST(code AS TEXT) NOT IN ({marks})", (username, *limited_codes))
        conn.execute("DELETE FROM club_members WHERE CAST(username AS TEXT) = ?", (username,))
        for club_id in club_ids:
            recalc_club_member_count(conn, club_id)  # Beta 137 (300#93)
        # Presente pendente recebido é estornado ao remetente antes de
        # a linha sumir no DELETE abaixo (o enviado ja foi cancelado
        # com estorno no inicio do reset, Beta 131).
        _refund_pending_gifts_to_recipient(conn, username)
        _purge_account_pairs(conn, username)
        conn.execute(
            # Beta 116 (S9): CAST casa status/jogadores em BLOB.
            "UPDATE games SET status = 'aborted', winner = 'aborted', termination_reason = 'Conta reiniciada.' "
            "WHERE CAST(status AS TEXT) IN ('active', 'waiting') AND (CAST(white_user AS TEXT) = ? OR CAST(black_user AS TEXT) = ? OR CAST(creator_user AS TEXT) = ?)",
            (username, username, username))
    invalidate_classic_profile_cache(username)  # Ciclo 8: pos-commit
    # Beta 120: saldo final vai na resposta (top-up de 24 h pode manter
    # o saldo abaixo de 100; o cliente mostra o valor real).
    # Beta 134 (residuo 500#36): como o logout — Clear-Site-Data e sem
    # token remember pendente para o after_request regravar.
    # Beta 140 (500#76, parcial): reset auditado, sem PII.
    record_security_event('account_reset', username=username)  # Beta 150 (500#76)
    return end_session_response({"success": True, "message": "Conta reiniciada com sucesso.", "coins": reset_coins}, clear_site_data=True)

@user_bp.route('/account/delete', methods=['POST'])
@rate_limit(max_requests=5, window_seconds=60)
def delete_account():
    """Exclui a conta e os dados pessoais (exigência da Play Store e direito da LGPD, art. 18). Acesso: logado na propria conta, com senha e autenticacao fresca."""
    data = _json_dict(request.get_json(silent=True))  # Beta 96: corpo nao-objeto nao e 500
    username = session.get('username')
    if not username or data.get('confirmation') != username:
        return jsonify({"error": "Digite o seu nome de usuário para confirmar a exclusão."}), 400

    with get_db() as conn:
        conn.execute("BEGIN IMMEDIATE")
        # Beta 72: mesma trava/ordem do reset (global, depois
        # user:{username}) — serializa com compra/resgate no PostgreSQL
        # sem deadlock (esses fluxos nunca pedem a trava global).
        begin_scoped_transaction(conn, f"user:{username}")
        user = conn.execute("SELECT id, password, google_sub, account_kind, age_band FROM users WHERE CAST(username AS TEXT) = ?", (username,)).fetchone()
        if not user:
            # Beta 134 (residuo 500#36): sessao orfa encerrada como
            # logout (sem cookie persistente regravado).
            return end_session_response({"error": "Conta não encontrada."}, clear_site_data=True), 404
        # Contas só com senha precisam provar a senha; contas vinculadas
        # ao Google precisam de autenticação fresca (<10 min) — sessão só
        # restaurada pelo remember-token não exclui a conta (Beta 87, C3).
        if google_sub_sane(user['google_sub']):  # Beta 133 (500#327)
            auth_time = session.get('auth_time')
            if isinstance(auth_time, bool) or not isinstance(auth_time, (int, float)) or not (0 <= time.time() - auth_time <= 600):  # Beta 117: futuro nao e fresco
                return jsonify({"error": "Entre de novo com sua conta para excluir a conta."}), 403
        if not google_sub_sane(user['google_sub']):  # Beta 133 (500#327)
            password = _text_field(data.get('password', ''))
            stored = _as_text(user['password'])  # Beta 95: idem no delete
            _v, _r, _exp = verify_password(stored, password) if _utf8_ok(password) else (False, False, False)
            if not _exp and isinstance(password, str) and _utf8_ok(password):
                check_password_limited(DUMMY_PASSWORD_HASH, password)  # Beta 136: tempo igual
            valid = _v
            if not valid:
                return jsonify({"error": "Senha incorreta."}), 403

        # Rodada 354/355: excluir conta de crianca exige tambem o
        # PIN do responsavel (a senha da crianca nao basta).
        if _as_text(user['account_kind']) == 'child' or \
                _as_text(user['age_band']) == 'under_13':
            from blueprints.privacy import _verify_pin
            _pin_ok, _pin_error = _verify_pin(
                conn, user['id'], data.get('pin'))
            if not _pin_ok:
                return jsonify({"error": _pin_error,
                                "error_code":
                                "guardian_pin_required"}), 403
        # Beta 141 (500#326): clube liderado com sucessor é transferido
        # (vice -> colíder -> mais antigo), como no reset; só apaga por
        # inteiro (guerras, votos, RSVPs e reações inclusive) sem
        # sucessor. Nos demais, a contagem é recalculada depois da
        # saída (decremento cego podia negativar). O purge abaixo roda
        # depois da transferência e só limpa quem saiu.
        member_club_ids = [r['club_id'] for r in conn.execute(
            "SELECT club_id FROM club_members WHERE CAST(username AS TEXT) = ?", (username,)).fetchall()]
        for club_id in _succeed_or_delete_led_clubs(conn, username):
            if club_id not in member_club_ids:
                member_club_ids.append(club_id)
        _purge_club_references(conn, username)
        _purge_account_tables(conn, username, _ACCOUNT_PURGE_DELETE_ONLY)
        _purge_account_residue(conn, username)  # Ciclo 3 (P3)
        # Idem ao reset: estorna o pendente recebido antes do DELETE.
        _refund_pending_gifts_to_recipient(conn, username)
        _purge_account_pairs(conn, username)
        for club_id in member_club_ids:
            recalc_club_member_count(conn, club_id)  # Beta 137 (300#93)
        conn.execute(
            # Beta 116 (S9): CAST casa status/jogadores em BLOB.
            "UPDATE games SET status = 'aborted', winner = 'aborted', termination_reason = 'Conta excluída.' "
            "WHERE CAST(status AS TEXT) IN ('active', 'waiting') AND (CAST(white_user AS TEXT) = ? OR CAST(black_user AS TEXT) = ? OR CAST(creator_user AS TEXT) = ?)",
            (username, username, username))
        # Beta 72: draw_offered_by/takeback_requested_by também guardavam
        # o username excluído. O histórico da partida fica, anonimizado.
        for column in ('white_user', 'black_user', 'creator_user',
                       'draw_offered_by', 'takeback_requested_by'):
            conn.execute(f"UPDATE games SET {column} = 'Conta excluída' WHERE CAST({column} AS TEXT) = ?", (username,))
        # O código promocional de uso único continua "usado", agora sem identificar ninguém.
        conn.execute("UPDATE promo_redemptions SET username = ? WHERE CAST(username AS TEXT) = ?", (f"excluida-{secrets.token_hex(6)}", username))  # Beta 116 (S9)
        # Beta 146 (500#258): denuncia feita por quem exclui fica na
        # fila (snapshot e prova de abuso), mas sem o nome do
        # denunciante; o livro anti-farm de XP de clube (500#328)
        # tambem fica, so com chave opaca (sem username gravado).
        conn.execute("UPDATE message_reports SET reporter = '' WHERE CAST(reporter AS TEXT) = ?", (username,))
        # Rodada 354/355: residuos legais/administrativos e
        # marcas em server_state saem junto (ver
        # _purge_legal_residue), sem heranca p/ conta homonima.
        _purge_legal_residue(conn, username, user['id'])
        conn.execute("DELETE FROM users WHERE CAST(username AS TEXT) = ?", (username,))

    invalidate_classic_profile_cache(username)  # Ciclo 8: pos-commit
    # Beta 140 (500#76, parcial): exclusao auditada, sem PII.
    record_security_event('account_delete', username=username)  # Beta 150 (500#76)
    # Beta 134 (residuo 500#36): idem reset — como o logout.
    return end_session_response({"success": True}, clear_site_data=True)

@user_bp.route('/account/google/unlink', methods=['POST'])
@rate_limit(max_requests=5, window_seconds=60)
def unlink_google():
    """Beta 142 (500#65): desvincula o Google (trocar = desvincular e
    vincular o novo). Exige autenticacao fresca (<10 min por senha
    ou Google, mesma regra do vinculo) E a senha atual provada —
    conta criada pelo Google tem senha aleatoria desconhecida e
    desvincular a trancaria fora; ela segue sem desvincular ate
    existir fluxo de definir senha (decisao do dono/frontend).
    Sucesso revoga todas as sessoes, como a troca de senha. Acesso: logado na propria conta, com autenticacao fresca e senha atual."""
    data = _json_dict(request.get_json(silent=True))  # Beta 96: corpo nao-objeto nao e 500
    username = session.get('username')
    if not username:
        return jsonify({"error": "Não autenticado."}), 401
    auth_time = session.get('auth_time')
    if session.get('auth_method') not in ('password', 'google') or \
            isinstance(auth_time, bool) or not isinstance(auth_time, (int, float)) \
            or not (0 <= time.time() - auth_time <= 600):  # Beta 117: futuro nao e fresco
        return jsonify({"error": "Por segurança, entre novamente e desvincule o Google em até 10 minutos."}), 403
    with get_db() as conn:
        conn.execute("BEGIN IMMEDIATE")
        user = conn.execute(
            "SELECT password, google_sub, auth_version FROM users "
            "WHERE CAST(username AS TEXT) = ?", (username,)).fetchone()  # Beta 110: BLOB
        if not user:
            return jsonify({"error": "Conta não encontrada."}), 404
        # Juiz 2 (10): crianca desvincula Google so com PIN do
        # responsavel.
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
        if not google_sub_sane(user['google_sub']):  # Beta 133 (500#327)
            return jsonify({"error": "Nenhuma conta Google vinculada."}), 409
        supplied = data.get('password', '')
        stored = _as_text(user['password'])  # Beta 92: BLOB decodifica
        _v, _r, _exp = verify_password(stored, supplied) \
            if isinstance(supplied, str) and _utf8_ok(supplied) and stored \
            else (False, False, False)
        if not _exp and isinstance(supplied, str) and _utf8_ok(supplied):
            check_password_limited(DUMMY_PASSWORD_HASH, supplied)  # Beta 136: tempo igual
        if not _v:
            record_security_event('google_unlink_failed', username=username, conn=conn)  # Beta 150 (500#76)
            return jsonify({"error": "Digite sua senha para desvincular o Google."}), 403
        if conn.execute(
                "UPDATE users SET google_sub = NULL, google_email = NULL, "
                "auth_version = ? WHERE CAST(username AS TEXT) = ?",
                (next_auth_version(user['auth_version']), username)).rowcount != 1:
            return jsonify({"error": "Conta não encontrada."}), 404
        # Beta 135 (500#10): outros aparelhos veem a marca no /auth/me.
        conn.execute(
            "INSERT INTO server_state (key, value) VALUES (?, ?) "
            "ON CONFLICT(key) DO UPDATE SET value = excluded.value",
            (f"google_email_changed:{username.casefold()}", repr(time.time())))
    revoke_user_sessions(username)
    record_security_event('google_unlinked', username=username)  # Beta 150 (500#76)
    return end_session_response(
        {"success": True, "message": "Conta Google desvinculada. Entre novamente."},
        clear_site_data=True)

def _item_nature(item):
    kind, cap = _UTILITY_DEFS.get(item, ('permanent', 0))
    return kind, cap


def _effective_price(item, currency):
    """(moeda, preco) espelhando a compra; None = nao vende assim."""
    if item in MISSION_ITEMS:
        return None
    if currency == 'pentacoins':
        price = PENTACOIN_ITEMS.get(item)
        return ('pentacoins', price) if price is not None else None
    if currency == 'camarcoins':
        price = SHOP_ITEMS.get(item)
        return ('camarcoins', price) if price is not None else None
    if item in NON_INVENTORY_ITEMS and item in PENTACOIN_ITEMS:
        return 'pentacoins', PENTACOIN_ITEMS[item]
    if item in SHOP_ITEMS:
        return 'camarcoins', SHOP_ITEMS[item]
    if item in PENTACOIN_ITEMS:
        return 'pentacoins', PENTACOIN_ITEMS[item]
    return None


def _record_purchase(conn, username, item, currency, price,
                     balance_after, idempotency_key, utility_before):
    nature, _cap = _item_nature(item)
    now = int(time.time())
    purchase_id = conn.execute(
        "INSERT INTO shop_purchases (username, item_id, currency, "
        "price, nature, idempotency_key, status, utility_before, "
        "created_at, undo_until) VALUES (?, ?, ?, ?, ?, ?, "
        "'completed', ?, ?, ?)",
        (username, item, currency, price, nature,
         idempotency_key or None,
         json.dumps(utility_before or {}), now,
         now + UNDO_WINDOW_SECONDS)).lastrowid
    _record_ledger(conn, username, currency, -price, balance_after,
                   'purchase', 'shop_purchase', purchase_id,
                   detail=item)
    return purchase_id


@user_bp.route('/shop/quote', methods=['POST'])
@rate_limit(max_requests=60, window_seconds=60)
def shop_quote():
    """Confirmacao de compra: preco/moeda/natureza/saldo do servidor,
    valida por 2 minutos. Acesso: logado (crianca/kids_lock barrados
    na guarda)."""
    username = session.get('username') or ''
    data = _json_dict(request.get_json(silent=True))
    item = _text_field(data.get('item', '')).strip()
    if 'currency' in data and not isinstance(data.get('currency'), str):
        return jsonify({"error": "Item inválido."}), 400
    currency = _text_field(data.get('currency', '')).strip()
    if currency not in ('', 'camarcoins', 'pentacoins'):
        return jsonify({"error": "Item inválido."}), 400
    if item in MISSION_ITEMS:
        return jsonify({"error": "Este item é exclusivo de missão: complete a missão para desbloquear."}), 403
    effective = _effective_price(item, currency)
    if effective is None:
        return jsonify({"error": "Item inválido."}), 400
    currency, price = effective
    nature, cap = _item_nature(item)
    with get_db() as conn:
        user = conn.execute(
            "SELECT coins, pentacoins, inventory FROM users "
            "WHERE CAST(username AS TEXT) = ?", (username,)).fetchone()
        if not user:
            return jsonify({"error": "Conta não encontrada."}), 404
        if item not in NON_INVENTORY_ITEMS and item in parse_inventory(
                user['inventory']):
            return jsonify({"error": "Você já possui este item.",
                            "code": "already_owned"}), 409
        if item in NON_INVENTORY_ITEMS and not can_grant(
                conn, username, item):
            return jsonify({"error": "Você já tem o máximo deste item. Use o que tem antes de comprar de novo.",
                            "code": "at_cap"}), 409
        quote = _create_quote(
            conn, username, 'purchase', item, currency, price,
            nature=nature,
            charges=1 if nature == 'charge' else 0,
            days=cap if nature == 'days' else 0, cap=cap)
    quote['item_name'] = (DUAL_PRICE_ITEM_NAMES.get(item)
                          or UTILITY_NAMES.get(item))
    return jsonify({"success": True, "quote": quote})


@user_bp.route('/wallet/ledger', methods=['GET'])
@rate_limit(max_requests=60, window_seconds=60)
def wallet_ledger():
    """Extrato de camarcoins/pentacoins. Acesso: logado, so o proprio."""
    username = session.get('username') or ''
    limit = parse_bounded_integer(request.args.get('limit'), 1, 200) or 50
    with get_db() as conn:
        begin_scoped_transaction(conn, f"user:{username}")
        balances = _ensure_opening(conn, username)
        if balances is None:
            return jsonify({"error": "Conta não encontrada."}), 404
        rows = conn.execute(
            "SELECT id, currency, delta, balance_after, kind, "
            "ref_type, ref_id, detail, created_at FROM wallet_ledger "
            "WHERE CAST(username AS TEXT) = ? ORDER BY id DESC LIMIT ?",
            (username, limit)).fetchall()
        purchases = conn.execute(
            "SELECT id, item_id, currency, price, nature, status, "
            "created_at, undo_until FROM shop_purchases WHERE "
            "CAST(username AS TEXT) = ? ORDER BY id DESC LIMIT 20",
            (username,)).fetchall()
    now = int(time.time())
    return jsonify({
        "success": True, "balances": balances,
        "entries": [{
            "id": r['id'], "currency": _as_text(r['currency']),
            "delta": _safe_int(r['delta']),
            "balance_after": _safe_int(r['balance_after']),
            "kind": _as_text(r['kind']),
            "ref_type": _as_text(r['ref_type']),
            "ref_id": _as_text(r['ref_id']),
            "detail": _as_text(r['detail']),
            "created_at": r['created_at']} for r in rows],
        "purchases": [{
            "id": r['id'], "item_id": _as_text(r['item_id']),
            "currency": _as_text(r['currency']),
            "price": _safe_int(r['price']),
            "nature": _as_text(r['nature']),
            "status": _as_text(r['status']),
            "created_at": r['created_at'],
            "undo_until": r['undo_until'],
            "can_undo": _as_text(r['status']) == 'completed'
            and now <= _safe_int(r['undo_until'])} for r in purchases]})


@user_bp.route('/shop/purchases/<int:purchase_id>/undo',
               methods=['POST'])
@rate_limit(max_requests=30, window_seconds=60)
def shop_undo_purchase(purchase_id):
    """Desfazer compra em 10 min, 1x: item nao equipado, carga
    intacta, temporario nao ativado. Acesso: logado dono."""
    username = session.get('username') or ''
    now = int(time.time())
    with get_db() as conn:
        begin_scoped_transaction(conn, f"user:{username}")
        purchase = conn.execute(
            "SELECT * FROM shop_purchases WHERE id = ? AND "
            "CAST(username AS TEXT) = ?", (purchase_id, username)).fetchone()
        if not purchase:
            return jsonify({"error": "Compra não encontrada."}), 404
        if _as_text(purchase['status']) != 'completed':
            return jsonify({"error": "Esta compra já foi desfeita."}), 409
        if now > _safe_int(purchase['undo_until']):
            return jsonify({"error": "O prazo para desfazer esta compra acabou."}), 409
        item = _as_text(purchase['item_id'])
        currency = _as_text(purchase['currency'])
        price = _safe_int(purchase['price'])
        nature = _as_text(purchase['nature']) or 'permanent'
        user = conn.execute(
            "SELECT coins, pentacoins, inventory, active_frame, "
            "active_banner, active_piece_skin, active_name_effect, "
            "util_status_text, util_title_text, util_profile_bg, "
            "util_notebook FROM users WHERE CAST(username AS TEXT) = ?",
            (username,)).fetchone()
        if not user:
            return jsonify({"error": "Conta não encontrada."}), 404
        equipped = item in {
            _as_text(user['active_frame']), _as_text(user['active_banner']),
            _as_text(user['active_piece_skin']),
            _as_text(user['active_name_effect'])}
        showcase = conn.execute(
            "SELECT 1 FROM user_showcase WHERE "
            "CAST(username AS TEXT) = ? AND CAST(item_key AS TEXT) = ?",
            (username, item)).fetchone()
        if equipped or showcase:
            return jsonify({"error": "Desequipe o item antes de desfazer a compra."}), 409
        try:
            before = json.loads(_as_text(purchase['utility_before']) or '{}')
        except ValueError:
            before = {}
        inventory = parse_inventory(user['inventory'])
        if nature == 'charge':
            state = utility_state(conn, username).get(item, {})
            if _safe_int(state.get('charges')) < _safe_int(
                    before.get('charges')) + 1:
                return jsonify({"error": "A carga já foi usada; não dá para desfazer."}), 409
            conn.execute(
                "UPDATE shop_utilities SET charges = charges - 1 "
                "WHERE CAST(username AS TEXT) = ? AND "
                "CAST(item_id AS TEXT) = ? AND charges >= 1",
                (username, item))
        elif nature == 'days':
            state = utility_state(conn, username).get(item, {})
            activated = (
                (item == 'util_status_30d'
                 and _as_text(user['util_status_text']).strip())
                or abs(float(state.get('expires_at') or 0)
                       - float(before.get('expires_after') or 0)) > 120)
            if activated:
                return jsonify({"error": "O item temporário já foi ativado; não dá para desfazer."}), 409
            conn.execute(
                "UPDATE shop_utilities SET expires_at = ? WHERE "
                "CAST(username AS TEXT) = ? AND CAST(item_id AS TEXT) = ?",
                (float(before.get('expires_at') or 0), username, item))
        else:
            if item not in inventory:
                return jsonify({"error": "O item não está mais na sua conta."}), 409
            if ((item == 'util_title_custom'
                 and _as_text(user['util_title_text']).strip())
                    or (item == 'util_profile_bg'
                        and _as_text(user['util_profile_bg']).strip())
                    or (item == 'util_notebook'
                        and _as_text(user['util_notebook']).strip())):
                return jsonify({"error": "O item já foi usado; não dá para desfazer."}), 409
            inventory.discard(item)
            conn.execute(
                "UPDATE users SET inventory = ? WHERE "
                "CAST(username AS TEXT) = ?",
                (json.dumps(sorted(inventory)), username))
        claimed = conn.execute(
            "UPDATE shop_purchases SET status = 'undone', undone_at = ? "
            "WHERE id = ? AND CAST(status AS TEXT) = 'completed'",
            (now, purchase_id))
        if claimed.rowcount != 1:
            conn.rollback()
            return jsonify({"error": "Esta compra já foi desfeita."}), 409
        column = 'pentacoins' if currency == 'pentacoins' else 'coins'
        conn.execute(
            f"UPDATE users SET {column} = CASE WHEN "
            f"COALESCE(CAST({column} AS INTEGER), 0) > 2147483647 - ? "
            f"THEN 2147483647 ELSE COALESCE(CAST({column} AS INTEGER), 0) "
            f"+ ? END WHERE CAST(username AS TEXT) = ?",
            (price, price, username))
        fresh = conn.execute(
            f"SELECT {column} AS balance FROM users WHERE "
            "CAST(username AS TEXT) = ?", (username,)).fetchone()
        balance = _safe_int(fresh['balance']) if fresh else 0
        _record_ledger(conn, username, currency, price, balance,
                       'purchase_undo', 'shop_purchase', purchase_id,
                       detail=item)
    return jsonify({"success": True, "purchase_id": purchase_id,
                    "currency": currency, "refunded": price,
                    "balance": balance,
                    "inventory": sorted(inventory)})


@user_bp.route('/purchase', methods=['POST'])
@rate_limit(max_requests=PURCHASE_RATE_LIMIT, window_seconds=SHOP_PROMO_RATE_WINDOW_SECONDS)
def purchase():
    """Compra item da loja com moedas e poe no inventario. Acesso: logado (so a propria conta; sem
    conta, 404).
    """
    data = _json_dict(request.get_json(silent=True))  # Beta 96: corpo nao-objeto nao e 500
    username = session.get('username') or ''
    item = _text_field(data.get('item', '')).strip()
    # Ciclo 2: item preco duplo aceita currency; servidor valida a
    # moeda contra a tabela (front nunca manda preco).
    # Ciclo 4 (A6): idem presente — currency nao-string recusada,
    # sem cair na moeda padrao da compra em silencio.
    if 'currency' in data and not isinstance(data.get('currency'), str):
        return jsonify({"error": "Item inválido."}), 400
    _currency = _text_field(data.get('currency', '')).strip()
    if _currency not in ('', 'camarcoins', 'pentacoins'):
        return jsonify({"error": "Item inválido."}), 400
    if _currency == 'pentacoins' and item not in PENTACOIN_ITEMS:
        return jsonify({"error": "Item inválido."}), 400
    if _currency == 'camarcoins' and item not in SHOP_ITEMS:
        return jsonify({"error": "Item inválido."}), 400
    price = None if _currency == 'pentacoins' else SHOP_ITEMS.get(item)

    if item in MISSION_ITEMS:
        return jsonify({"error": "Este item é exclusivo de missão: complete a missão para desbloquear."}), 403
    # (C) confirmacao obrigatoria + idempotencia: quote do servidor
    # (2 min) amarra item/moeda/preco/saldo; repetir a mesma chave
    # devolve a compra ja feita sem debitar de novo (duplo clique).
    _effective = _effective_price(item, _currency)
    if _effective is None:
        return jsonify({"error": "Item inválido."}), 400
    _eff_currency, _eff_price = _effective
    _idem_key = data.get('idempotency_key')
    if _idem_key is not None and (not isinstance(_idem_key, str)
                                  or len(_idem_key) > 80):
        return jsonify({"error": "Item inválido."}), 400
    _idem_key = (_idem_key or '').strip() or None
    with get_db() as conn:
        begin_scoped_transaction(conn, f"user:{username}")
        if _idem_key:
            _previous = conn.execute(
                "SELECT id, item_id, currency, price, status FROM "
                "shop_purchases WHERE CAST(username AS TEXT) = ? AND "
                "idempotency_key = ?", (username, _idem_key)).fetchone()
            if _previous:
                if (_as_text(_previous['item_id']) != item
                        or _as_text(_previous['currency']) != _eff_currency):
                    return jsonify({"error": "Chave de confirmação já usada em outra compra."}), 409
                _bal = conn.execute(
                    "SELECT coins, pentacoins, inventory FROM users "
                    "WHERE CAST(username AS TEXT) = ?",
                    (username,)).fetchone()
                return jsonify({
                    "success": True, "already_processed": True,
                    "purchase_id": _previous['id'],
                    "coins": _safe_int(_bal['coins']) if _bal else 0,
                    "pentacoins": _safe_int(_bal['pentacoins']) if _bal else 0,
                    "inventory": sorted(parse_inventory(
                        _bal['inventory'])) if _bal else []})
        _quote = _claim_quote(conn, username, data.get('quote_token'),
                              'purchase', item, _eff_currency)
        if _quote is None or _safe_int(_quote['price']) != _eff_price:
            conn.rollback()
            return jsonify({
                "error": "Confirme a compra de novo para continuar.",
                "code": "confirmation_required"}), 409
    if item in NON_INVENTORY_ITEMS:
        # Rodada 350: consumivel/temporario concede carga/validade
        # (core/utilities.py), nunca entra no inventario. Teto
        # conferido ANTES do debito: comprar alem do maximo nao
        # cobra nada. Debito guardado por saldo + concessao na
        # mesma transacao com a trava do usuario.
        _penta_util = _eff_currency == 'pentacoins'  # (C) moeda confirmada
        _util_price = _eff_price
        _col = 'pentacoins' if _penta_util else 'coins'
        with get_db() as conn:
            begin_scoped_transaction(conn, f"user:{username}")
            user = conn.execute(
                f"SELECT {_col} AS balance, inventory FROM users "
                "WHERE CAST(username AS TEXT) = ?",
                (username,)).fetchone()
            if not user:
                return jsonify({"error": "Conta não encontrada."}), 404
            if not can_grant(conn, username, item):
                return jsonify({"error": "Você já tem o máximo deste item. Use o que tem antes de comprar de novo."}), 409
            _util_before = dict(utility_state(conn, username).get(item, {}))
            if _safe_int(user['balance']) < _util_price:
                return jsonify({"error": "Pentacoins insuficientes." if _penta_util else "Camarcoins insuficientes."}), 400
            debit = conn.execute(
                f"UPDATE users SET {_col} = "
                f"COALESCE(CAST({_col} AS INTEGER), 0) - ? "
                "WHERE CAST(username AS TEXT) = ? "
                f"AND COALESCE(CAST({_col} AS INTEGER), 0) >= ?",
                (_util_price, username, _util_price))
            if debit.rowcount != 1:
                conn.rollback()
                return jsonify({"error": "Pentacoins insuficientes." if _penta_util else "Camarcoins insuficientes."}), 400
            if not grant_utility(conn, username, item):
                conn.rollback()
                return jsonify({"error": "Você já tem o máximo deste item. Use o que tem antes de comprar de novo."}), 409
            _fresh = conn.execute(
                f"SELECT {_col} AS balance FROM users "
                "WHERE CAST(username AS TEXT) = ?",
                (username,)).fetchone()
            _balance = _safe_int(_fresh['balance']) if _fresh else 0
            _state = utility_state(conn, username)
            _inventory = sorted(parse_inventory(user['inventory']))
            _util_before['expires_after'] = _state.get(item, {}).get(
                'expires_at', 0)
            _purchase_id = _record_purchase(
                conn, username, item, _eff_currency, _util_price,
                _balance, _idem_key, _util_before)
        return jsonify({"success": True, "purchase_id": _purchase_id,
                        _col: _balance,
                        "inventory": _inventory,
                        "utility": _state.get(item),
                        "utilities": _state})
    if price is None and item in PENTACOIN_ITEMS:
        # Beta 294: catalogo premium so com pentacoin (atomico).
        penta_price = PENTACOIN_ITEMS[item]
        with get_db() as conn:
            begin_scoped_transaction(conn, f"user:{username}")
            user = conn.execute(
                "SELECT pentacoins, inventory FROM users WHERE CAST(username AS TEXT) = ?",
                (username,)).fetchone()
            if not user:
                return jsonify({"error": "Conta não encontrada."}), 404
            # Ciclo 2: guarda+releitura igual a compra camarcoins (a
            # escrita absoluta apagava item de promo/grant concorrente).
            read_inventory = _as_text(user['inventory'])
            read_balance = _safe_int(user['pentacoins'])
            inventory = parse_inventory(read_inventory)
            balance = read_balance
            updated = None
            for _attempt in range(PURCHASE_WRITE_ATTEMPTS):
                inventory = parse_inventory(read_inventory)
                if item in inventory:
                    return jsonify({"success": True, "already_owned": True,
                                    "pentacoins": read_balance,
                                    "inventory": sorted(inventory)})
                if read_balance < penta_price:
                    return jsonify({"error": "Pentacoins insuficientes."}), 400
                inventory.add(item)
                updated = conn.execute(
                    "UPDATE users SET pentacoins = COALESCE(CAST(pentacoins AS INTEGER), 0) - ?, "
                    "inventory = ? WHERE CAST(username AS TEXT) = ? "
                    "AND COALESCE(CAST(pentacoins AS INTEGER), 0) >= ? "
                    "AND COALESCE(CAST(inventory AS TEXT), '') = COALESCE(?, '')",
                    (penta_price, json.dumps(sorted(inventory)), username,
                     penta_price, read_inventory))
                if updated.rowcount == 1:
                    break
                fresh = conn.execute(
                    "SELECT pentacoins, inventory FROM users WHERE CAST(username AS TEXT) = ?",
                    (username,)).fetchone()
                if not fresh:
                    return jsonify({"error": "Conta não encontrada."}), 404
                read_balance = _safe_int(fresh['pentacoins'])
                read_inventory = _as_text(fresh['inventory'])
            if updated is None or updated.rowcount != 1:
                return jsonify({"error": "Seu inventário mudou; tente de novo."}), 409
            balance = read_balance - penta_price
            row = conn.execute(
                "SELECT pentacoins FROM users WHERE CAST(username AS TEXT) = ?",
                (username,)).fetchone()
            balance = _safe_int(row['pentacoins']) if row else balance - penta_price
            _purchase_id = _record_purchase(
                conn, username, item, 'pentacoins', penta_price,
                balance, _idem_key, {})
        return jsonify({"success": True, "purchase_id": _purchase_id,
                        "pentacoins": balance,
                        "inventory": sorted(inventory)})
    if price is None:
        return jsonify({"error": "Item inválido."}), 400

    with get_db() as conn:
        begin_scoped_transaction(conn, f"user:{username}")
        user = conn.execute("SELECT coins, inventory FROM users WHERE CAST(username AS TEXT) = ?", (username,)).fetchone()
        if not user:
            return jsonify({"error": "Conta não encontrada."}), 404
        coins = _safe_int(user['coins'])  # Beta 72: coins NULL não é 500
        inventory = parse_inventory(user['inventory'])
        if item in inventory:
            return jsonify({"success": True, "already_owned": True, "coins": coins, "inventory": sorted(inventory)})
        if coins < price:
            return jsonify({"error": "Camarcoins insuficientes."}), 400
        # Beta 79: a escrita também guarda o inventário lido, com releitura
        # (padrão do promo da Beta 66 e do presente). A trava da compra é
        # user:{username} e a do promo unlock_all é a global — no
        # PostgreSQL não serializam, e a escrita absoluta apagava item
        # desbloqueado por código concorrente. Sem casar, relê a linha e
        # refaz a união; se o item entrou por outro caminho, devolve
        # already_owned sem debitar de novo.
        read_inventory = _as_text(user['inventory'])  # Beta 92: BLOB não quebra a guarda
        read_coins = coins
        remaining_coins = read_coins - price
        updated = None
        for _attempt in range(PURCHASE_WRITE_ATTEMPTS):
            inventory = parse_inventory(read_inventory)
            if item in inventory:
                return jsonify({"success": True, "already_owned": True, "coins": read_coins, "inventory": sorted(inventory)})
            if read_coins < price:
                return jsonify({"error": "Camarcoins insuficientes."}), 400
            inventory.add(item)
            remaining_coins = read_coins - price
            updated = conn.execute(
                "UPDATE users SET coins = COALESCE(CAST(coins AS INTEGER), 0) - ?, inventory = ? WHERE CAST(username AS TEXT) = ? AND COALESCE(CAST(coins AS INTEGER), 0) >= ? AND COALESCE(CAST(inventory AS TEXT), '') = COALESCE(?, '')",
                (price, json.dumps(sorted(inventory)), username, price, read_inventory)
            )
            if updated.rowcount == 1:
                break
            fresh = conn.execute("SELECT coins, inventory FROM users WHERE CAST(username AS TEXT) = ?", (username,)).fetchone()
            if not fresh:
                return jsonify({"error": "Conta não encontrada."}), 404
            read_coins = _safe_int(fresh['coins'])
            read_inventory = _as_text(fresh['inventory'])  # Beta 92
        if updated is None or updated.rowcount != 1:
            return jsonify({"error": "Camarcoins insuficientes."}), 400
        remaining_coins = _stored_coins(conn, username, remaining_coins)  # Beta 109 (300#132)
        _purchase_id = _record_purchase(
            conn, username, item, 'camarcoins', price,
            remaining_coins, _idem_key, {})

    return jsonify({"success": True, "purchase_id": _purchase_id,
                    "coins": remaining_coins,
                    "inventory": sorted(inventory)})


# --- Rodada 350 (frente extra): uso das utilidades da loja -------
# Compra/presente concedem (core/utilities.py); aqui o dono usa.
# Toda rota e da sessao (username do cliente nunca manda) e a
# posse/validade e conferida no servidor em cada uso.

def _utility_owned(conn, username, item_id):
    row = conn.execute(
        "SELECT inventory FROM users WHERE CAST(username AS TEXT) = ?",
        (username,)).fetchone()
    return bool(row) and item_id in parse_inventory(row['inventory'])


def _utilities_payload(conn, username):
    user = conn.execute(
        "SELECT coins, pentacoins, inventory, country_code, "
        "util_status_text, util_title_text, util_profile_bg, "
        "util_notebook, util_vault_coins FROM users "
        "WHERE CAST(username AS TEXT) = ?", (username,)).fetchone()
    if not user:
        return None
    inventory = parse_inventory(user['inventory'])
    state = utility_state(conn, username)
    favorites = [r['game_id'] for r in conn.execute(
        "SELECT CAST(game_id AS TEXT) AS game_id "
        "FROM user_favorite_games "
        "WHERE CAST(username AS TEXT) = ? "
        "ORDER BY created_at DESC, game_id DESC LIMIT ?",
        (username, FAVORITE_GAMES_MAX)).fetchall()]
    recent = []
    if 'util_favorite_games' in inventory:
        recent = [{
            'game_id': _as_text(r['id']),
            'white_user': _as_text(r['white_user']),
            'black_user': _as_text(r['black_user']),
            'status': _as_text(r['status']),
            'winner': _as_text(r['winner']),
            'created_at': _as_text(r['created_at']),
            'favorite': _as_text(r['id']) in favorites,
        } for r in conn.execute(
            "SELECT id, white_user, black_user, status, winner, "
            "created_at FROM games "
            "WHERE CAST(white_user AS TEXT) = ? "
            "OR CAST(black_user AS TEXT) = ? "
            "ORDER BY created_at DESC, id DESC LIMIT 20",
            (username, username)).fetchall()]
    return {
        'success': True,
        'coins': _safe_int(user['coins']),
        'pentacoins': _safe_int(user['pentacoins']),
        'owned': sorted(i for i in UTILITY_ITEMS if i in inventory),
        'utilities': state,
        'country_code': _as_text(user['country_code']),
        'status_text': _as_text(user['util_status_text']),
        'status_active': state['util_status_30d']['active'],
        'title_text': _as_text(user['util_title_text']),
        'profile_bg': _as_text(user['util_profile_bg']),
        'notebook': _as_text(user['util_notebook']),
        'vault_coins': max(0, _safe_int(user['util_vault_coins'])),
        'favorites': favorites,
        'recent_games': recent,
    }


@user_bp.route('/utilities/state', methods=['GET'])
@rate_limit(max_requests=60, window_seconds=60)
def utilities_state():
    """Estado das utilidades do dono (cargas, validade, campos)."""
    username = session.get('username') or ''
    if not username:
        return jsonify({"error": "Não autenticado."}), 401
    with get_db() as conn:
        payload = _utilities_payload(conn, username)
    if payload is None:
        return jsonify({"error": "Conta não encontrada."}), 404
    return jsonify(payload)


@user_bp.route('/utilities/profile', methods=['POST'])
@rate_limit(max_requests=20, window_seconds=60)
def utilities_profile():
    """Status (temporario), titulo e fundo do perfil (permanentes).

    Campo enviado sem a utilidade/validade e recusado sem gravar
    nada; texto vazio limpa o campo (sempre permitido).
    """
    username = session.get('username') or ''
    if not username:
        return jsonify({"error": "Não autenticado."}), 401
    data = _json_dict(request.get_json(silent=True))
    if set(data) - {'status_text', 'title_text', 'profile_bg',
                    'username'}:
        return jsonify({"error": "Dados inválidos."}), 400
    updates = {}
    for field, limit in (('status_text', STATUS_MAX_CHARS),
                         ('title_text', TITLE_MAX_CHARS)):
        if field not in data:
            continue
        if not isinstance(data[field], str):
            return jsonify({"error": "Dados inválidos."}), 400
        text = unicodedata.normalize(
            'NFC', _text_field(data[field]).strip())
        if (len(text) > limit
                or any(ord(c) < 32 for c in text)
                or name_has_unsafe_chars(text)
                or re.search(r'(https?://|www\.|\b[a-z0-9-]+\.[a-z]{2,}\b)', text, re.I)):
            return jsonify({"error": "Texto inválido ou longo demais."}), 400
        if field == 'title_text' and text and is_reserved_name(text):
            return jsonify({"error": "Esse título não pode ser usado."}), 400
        updates[field] = text
    if 'profile_bg' in data:
        if data['profile_bg'] not in PROFILE_BG_CHOICES + ('',):
            return jsonify({"error": "Fundo inválido."}), 400
        updates['profile_bg'] = data['profile_bg']
    if not updates:
        return jsonify({"error": "Nada para salvar."}), 400
    with get_db() as conn:
        conn.execute("BEGIN IMMEDIATE")
        if updates.get('status_text') and not utility_active(
                conn, username, 'util_status_30d'):
            return jsonify({"error": "Seu Status no Perfil não está ativo. Renove na loja para usar."}), 403
        if updates.get('title_text') and not _utility_owned(
                conn, username, 'util_title_custom'):
            return jsonify({"error": "Você ainda não tem o Título Personalizado."}), 403
        if updates.get('profile_bg') and not _utility_owned(
                conn, username, 'util_profile_bg'):
            return jsonify({"error": "Você ainda não tem o Fundo de Perfil."}), 403
        columns = {'status_text': 'util_status_text',
                   'title_text': 'util_title_text',
                   'profile_bg': 'util_profile_bg'}
        assignments = ', '.join(f"{columns[k]} = ?" for k in updates)
        updated = conn.execute(
            f"UPDATE users SET {assignments} "
            "WHERE CAST(username AS TEXT) = ?",
            (*updates.values(), username))
        if updated.rowcount != 1:
            conn.rollback()
            return jsonify({"error": "Conta não encontrada."}), 404
        payload = _utilities_payload(conn, username)
    return jsonify(payload)


@user_bp.route('/utilities/notebook', methods=['POST'])
@rate_limit(max_requests=20, window_seconds=60)
def utilities_notebook():
    """Caderno privado do dono (so ele le; nunca vai ao perfil)."""
    username = session.get('username') or ''
    if not username:
        return jsonify({"error": "Não autenticado."}), 401
    data = _json_dict(request.get_json(silent=True))
    if not isinstance(data.get('notebook'), str):
        return jsonify({"error": "Dados inválidos."}), 400
    text = _text_field(data['notebook'])[:NOTEBOOK_MAX_CHARS + 1]
    if len(text) > NOTEBOOK_MAX_CHARS:
        return jsonify({"error": "Caderno cheio: no máximo 2.000 caracteres."}), 400
    with get_db() as conn:
        conn.execute("BEGIN IMMEDIATE")
        if not _utility_owned(conn, username, 'util_notebook'):
            return jsonify({"error": "Você ainda não tem o Caderno do Enxadrista."}), 403
        conn.execute(
            "UPDATE users SET util_notebook = ? "
            "WHERE CAST(username AS TEXT) = ?", (text, username))
        payload = _utilities_payload(conn, username)
    return jsonify(payload)


@user_bp.route('/utilities/vault', methods=['POST'])
@rate_limit(max_requests=20, window_seconds=60)
def utilities_vault():
    """Cofre: guardar/retirar camarcoins (sem juros, sem farm).

    Guardado nao gasta em loja/presente/doacao (sai do saldo);
    retirar devolve ao saldo. Debito sempre guardado por saldo.
    """
    username = session.get('username') or ''
    if not username:
        return jsonify({"error": "Não autenticado."}), 401
    data = _json_dict(request.get_json(silent=True))
    amount = parse_bounded_integer(data.get('amount'), 1, 1_000_000)
    direction = data.get('direction')
    if amount is None or direction not in ('in', 'out'):
        return jsonify({"error": "Valor inválido."}), 400
    with get_db() as conn:
        conn.execute("BEGIN IMMEDIATE")
        begin_scoped_transaction(conn, f"user:{username}")
        if not _utility_owned(conn, username, 'util_vault'):
            return jsonify({"error": "Você ainda não tem o Cofre de Camarcoins."}), 403
        if direction == 'in':
            moved = conn.execute(
                "UPDATE users SET coins = "
                "COALESCE(CAST(coins AS INTEGER), 0) - ?, "
                "util_vault_coins = CASE WHEN "
                "COALESCE(CAST(util_vault_coins AS INTEGER), 0) "
                "> 2147483647 - ? THEN 2147483647 ELSE "
                "COALESCE(CAST(util_vault_coins AS INTEGER), 0) + ? END "
                "WHERE CAST(username AS TEXT) = ? "
                "AND COALESCE(CAST(coins AS INTEGER), 0) >= ? "
                "AND COALESCE(CAST(util_vault_coins AS INTEGER), 0) "
                "<= 2147483647 - ?",
                (amount, amount, amount, username, amount, amount))
        else:
            moved = conn.execute(
                "UPDATE users SET util_vault_coins = "
                "COALESCE(CAST(util_vault_coins AS INTEGER), 0) - ?, "
                "coins = CASE WHEN "
                "COALESCE(CAST(coins AS INTEGER), 0) "
                "> 2147483647 - ? THEN 2147483647 ELSE "
                "COALESCE(CAST(coins AS INTEGER), 0) + ? END "
                "WHERE CAST(username AS TEXT) = ? "
                "AND COALESCE(CAST(util_vault_coins AS INTEGER), 0) >= ? "
                "AND COALESCE(CAST(coins AS INTEGER), 0) "
                "<= 2147483647 - ?",
                (amount, amount, amount, username, amount, amount))
        if moved.rowcount != 1:
            conn.rollback()
            return jsonify({"error": "Saldo insuficiente para esse valor."}), 400
        payload = _utilities_payload(conn, username)
    return jsonify(payload)


@user_bp.route('/utilities/country', methods=['POST'])
@rate_limit(max_requests=10, window_seconds=60)
def utilities_country():
    """Vale Troca de Bandeira: troca o pais 1x por carga."""
    username = session.get('username') or ''
    if not username:
        return jsonify({"error": "Não autenticado."}), 401
    data = _json_dict(request.get_json(silent=True))
    code = _text_field(data.get('country_code', '')).strip().upper()
    # Volta 1 da 350: só país com bandeira no jogo; código inválido
    # é recusado aqui, antes de consumir a carga do vale.
    if code not in FLAG_COUNTRY_CODES:
        return jsonify({"error": "País inválido."}), 400
    with get_db() as conn:
        conn.execute("BEGIN IMMEDIATE")
        row = conn.execute(
            "SELECT country_code FROM users "
            "WHERE CAST(username AS TEXT) = ?", (username,)).fetchone()
        if not row:
            return jsonify({"error": "Conta não encontrada."}), 404
        if _as_text(row['country_code']).upper() == code:
            return jsonify({"error": "Essa já é a sua bandeira."}), 400
        if not consume_charge(conn, username, 'util_country_change'):
            return jsonify({"error": "Você não tem o Vale Troca de Bandeira."}), 403
        conn.execute(
            "UPDATE users SET country_code = ?, country_locked = 1 "
            "WHERE CAST(username AS TEXT) = ?", (code, username))
        payload = _utilities_payload(conn, username)
    return jsonify(payload)


@user_bp.route('/utilities/favorites', methods=['POST'])
@rate_limit(max_requests=30, window_seconds=60)
def utilities_favorites():
    """Favoritar/desfavoritar partida propria (teto 50)."""
    username = session.get('username') or ''
    if not username:
        return jsonify({"error": "Não autenticado."}), 401
    data = _json_dict(request.get_json(silent=True))
    game_id = _text_field(data.get('game_id', '')).strip()
    if not game_id or len(game_id) > 128:
        return jsonify({"error": "Partida inválida."}), 400
    with get_db() as conn:
        conn.execute("BEGIN IMMEDIATE")
        if not _utility_owned(conn, username, 'util_favorite_games'):
            return jsonify({"error": "Você ainda não tem Partidas Favoritas."}), 403
        game = conn.execute(
            "SELECT id FROM games WHERE CAST(id AS TEXT) = ? AND ("
            "CAST(white_user AS TEXT) = ? OR "
            "CAST(black_user AS TEXT) = ?)",
            (game_id, username, username)).fetchone()
        if not game:
            return jsonify({"error": "Partida não encontrada."}), 404
        existing = conn.execute(
            "SELECT 1 FROM user_favorite_games "
            "WHERE CAST(username AS TEXT) = ? "
            "AND CAST(game_id AS TEXT) = ?",
            (username, game_id)).fetchone()
        if existing:
            conn.execute(
                "DELETE FROM user_favorite_games "
                "WHERE CAST(username AS TEXT) = ? "
                "AND CAST(game_id AS TEXT) = ?",
                (username, game_id))
        else:
            count = conn.execute(
                "SELECT COUNT(*) AS n FROM user_favorite_games "
                "WHERE CAST(username AS TEXT) = ?",
                (username,)).fetchone()['n']
            if _safe_int(count) >= FAVORITE_GAMES_MAX:
                return jsonify({"error": "Favoritas cheias: no máximo 50 partidas."}), 409
            conn.execute(
                "INSERT INTO user_favorite_games (username, game_id) "
                "VALUES (?, ?)", (username, game_id))
        payload = _utilities_payload(conn, username)
    return jsonify(payload)


@user_bp.route('/redeem_promo', methods=['POST'])
@rate_limit(max_requests=PROMO_RATE_LIMIT, window_seconds=SHOP_PROMO_RATE_WINDOW_SECONDS, by_ip=True)  # Beta 121: balde por IP (farm de alts resgatando promo)
def redeem_promo():
    """Resgata codigo promocional uma vez por conta. Acesso: logado; codigo marcado admin_only so
    para admin.
    """
    data = _json_dict(request.get_json(silent=True))  # Beta 96: corpo nao-objeto nao e 500
    code = _text_field(data.get('code', '')).strip().lower()
    username = session.get('username') or ''

    if not username or not code:
        return jsonify({"error": "Dados inválidos."}), 400

    # Beta 136 (500#226): lockout de chute por IP+conta (10/15min),
    # alem do rate generico; codigo nunca entra na chave/log.
    _promo_key = f"promo:{request.remote_addr or 'unknown'}:{username.casefold()}"
    if promo_failures.peek_count(_promo_key, PROMO_LOCKOUT_WINDOW_SECONDS) >= PROMO_LOCKOUT_MAX_FAILURES:
        response = jsonify({"error": "Muitas tentativas. Aguarde alguns minutos e tente de novo."})
        response.headers['Retry-After'] = str(promo_failures.retry_after(_promo_key, PROMO_LOCKOUT_MAX_FAILURES, PROMO_LOCKOUT_WINDOW_SECONDS) or PROMO_LOCKOUT_WINDOW_SECONDS)
        return response, 429
    # Beta 151 (500#134): promos escassas nao tem texto puro no
    # fonte; find_promo_code casa pelo hash e devolve a chave de
    # armazenamento (hash) que vai para promo_redemptions.
    _promo_found = find_promo_code(code)
    promo_config = _promo_found[1] if _promo_found else None
    # Integracao 1 (E4): unlock_all de exemplo com prefixo/sufixo ou
    # marca+digitos nunca resgata, mesmo se constants tiver sido
    # importado antes da limpeza do ambiente em core/config.py.
    # So o unlock_all: promo escassa legitima nao e afetada.
    if promo_config and promo_config.get('type') == 'unlock_all' \
            and predictable_promo_code(code):
        promo_failures.record(_promo_key)
        return jsonify({"error": "Código promocional inválido ou expirado."}), 400
    promo_storage = _promo_found[0] if _promo_found else code
    if not promo_config:
        promo_failures.record(_promo_key)
        return jsonify({"error": "Código promocional inválido ou expirado."}), 400

    if promo_config.get('admin_only') and not is_user_admin(username):
        # Beta 97: mesma resposta de código inválido — confirmar que o
        # código existe e é de admin era oráculo para quem chuta códigos.
        # Ciclo 8: conta falha no lockout igual a codigo inexistente —
        # sem registrar, intercalar o codigo admin nao travava nunca
        # e o timing do lockout confirmava a existencia dele.
        promo_failures.record(_promo_key)
        return jsonify({"error": "Código promocional inválido ou expirado."}), 400
    if promo_config.get('type') not in ('unlock_all', 'coins'):
        # Beta 97: tipo desconhecido não consome a redemption nem finge sucesso.
        promo_failures.record(_promo_key)  # Ciclo 8: idem acima
        return jsonify({"error": "Código promocional inválido ou expirado."}), 400

    with get_db() as conn:
        conn.execute("BEGIN IMMEDIATE")
        user = conn.execute("SELECT id, coins, inventory FROM users WHERE CAST(username AS TEXT) = ?", (username,)).fetchone()
        if not user:
            return jsonify({"error": "Conta não encontrada."}), 404

        # Beta 116 (S11): CAST casa code/username em BLOB (resgate duplo).
        # Beta 151 (500#134): casa a chave-hash e a linha legada em
        # texto puro (pre-migracao) — resgate antigo nao rearma.
        used = conn.execute("SELECT 1 FROM promo_redemptions WHERE CAST(code AS TEXT) IN (?, ?) AND CAST(username AS TEXT) = ?", (promo_storage, code, username)).fetchone()
        if used:
            return jsonify({"error": "Este código já foi usado nesta conta."}), 400

        max_global = promo_config.get('max_global_uses')
        if max_global is not None:
            g_count = conn.execute("SELECT COUNT(DISTINCT CAST(username AS TEXT)) as cnt FROM promo_redemptions WHERE CAST(code AS TEXT) IN (?, ?)", (promo_storage, code)).fetchone()  # Beta 116 (S11): BLOB e texto são o mesmo usuário; Beta 151: hash + legado
            if g_count and g_count['cnt'] >= max_global:
                return jsonify({"error": f"Limite global de {max_global} utilizadores atingido para este código."}), 400

        conn.execute("INSERT INTO promo_redemptions (code, username) VALUES (?, ?)", (promo_storage, username))  # Beta 151: grava hash, nunca o codigo
        response_data = {"success": True}

        if promo_config['type'] == 'unlock_all':
            # Beta 66: escrita guardada com releitura, como nas liquidações
            # da Beta 65. Este endpoint usa a trava global (BEGIN IMMEDIATE)
            # e a compra/presente usam a trava por escopo user:{username} —
            # no PostgreSQL as duas NÃO se serializam. Antes, o inventário e
            # o saldo eram gravados absolutos a partir da leitura inicial:
            # uma compra concorrente entre a leitura e esta escrita era
            # apagada (item pago sumia do inventário e o débito voltava).
            # Agora o UPDATE só vale sobre os valores lidos; sem casar,
            # relê a linha atual, refaz a união do inventário e preserva a
            # variação de saldo concorrente sobre o set_coins pretendido.
            set_coins = promo_config.get('set_coins')
            base_coins = _safe_int(user['coins'])  # Beta 72
            read_inventory = _as_text(user['inventory'])  # Beta 92: BLOB não quebra a guarda
            read_coins = _safe_int(user['coins'])
            owned_items = sorted((parse_inventory(read_inventory) | set(SHOP_ITEMS.keys()) | set(MISSION_ITEMS.keys()) | set(PENTACOIN_ITEMS.keys())) - NON_INVENTORY_ITEMS)  # Beta 297 premium; rodada 350: consumivel/temporario nao entra no inventario
            applied = False
            for _attempt in range(PROMO_UNLOCK_WRITE_ATTEMPTS):
                if set_coins is not None:
                    # Beta 72: alvo nunca abaixo de 0 — gasto concorrente
                    # maior que o set_coins deixava o saldo negativo.
                    target_coins = 0 if _safe_int(set_coins) < 0 else max(read_coins, _safe_int(set_coins) + (read_coins - base_coins))  # Beta 96: unlock nao reduz saldo
                    # Beta 82: guarda com COALESCE(coins, 0) — com coins
                    # NULL, `coins = 0` nunca casava e o unlock_all
                    # respondia 400 para sempre (todas as tentativas).
                    updated = conn.execute(
                        "UPDATE users SET inventory = ?, coins = ?, promo_count = COALESCE(CAST(promo_count AS INTEGER), 0) + 1 WHERE CAST(username AS TEXT) = ? AND COALESCE(CAST(coins AS INTEGER), 0) = ? AND COALESCE(CAST(inventory AS TEXT), '') = COALESCE(?, '')",  # Beta 109 (300#134): unlock_all conta no promo_count
                        (json.dumps(owned_items), target_coins, username, read_coins, read_inventory),
                    )
                else:
                    target_coins = read_coins
                    updated = conn.execute(
                        "UPDATE users SET inventory = ?, promo_count = COALESCE(CAST(promo_count AS INTEGER), 0) + 1 WHERE CAST(username AS TEXT) = ? AND COALESCE(CAST(inventory AS TEXT), '') = COALESCE(?, '')",  # Beta 109 (300#134)
                        (json.dumps(owned_items), username, read_inventory),
                    )
                if updated.rowcount == 1:
                    applied = True
                    break
                fresh = conn.execute("SELECT coins, inventory FROM users WHERE CAST(username AS TEXT) = ?", (username,)).fetchone()
                if not fresh:
                    break
                read_coins = _safe_int(fresh['coins'])
                read_inventory = _as_text(fresh['inventory'])  # Beta 92
                owned_items = sorted((parse_inventory(read_inventory) | set(SHOP_ITEMS.keys()) | set(MISSION_ITEMS.keys()) | set(PENTACOIN_ITEMS.keys())) - NON_INVENTORY_ITEMS)  # Beta 297 premium; rodada 350: consumivel/temporario nao entra no inventario
            if not applied:
                conn.rollback()
                return jsonify({"error": "Não foi possível aplicar o código agora; tente novamente."}), 400
            response_data['inventory'] = owned_items
            if set_coins is not None:
                response_data['coins'] = _stored_coins(conn, username, target_coins)  # Beta 109 (300#132)
            # Beta 297: +100 pentacoins uma unica vez, na hora do
            # resgate (idempotente via pentacoin_grants; quem ja
            # resgatou antes recebe retroativo no /auth/me).
            grant_pentacoins(conn, username, 'adm_unlock_100')
            _penta_row = conn.execute(
                "SELECT pentacoins FROM users WHERE CAST(username AS TEXT) = ?",
                (username,)).fetchone()
            response_data['pentacoins'] = _safe_int(
                _penta_row['pentacoins']) if _penta_row else 0
            response_data['message'] = "Todos os itens da loja foram liberados com sucesso!"
        elif promo_config['type'] == 'coins':
            amount = promo_config['amount']
            new_coins = _safe_int(user['coins']) + amount  # Beta 72
            # Beta 64: crédito atômico (coins + ?), não absoluto a partir da
            # leitura. Com o valor absoluto, um gasto concorrente com trava
            # por escopo (a compra) entre a leitura e este UPDATE era
            # apagado — o saldo voltava ao valor lido + prêmio, como se a
            # compra não tivesse acontecido (dinheiro de graça).
            # Beta 82: COALESCE nos dois — com coins/promo_count NULL o
            # prêmio e o contador sumiam, mas a redemption já estava
            # gravada (segunda tentativa: "já usado").
            conn.execute("UPDATE users SET coins = CASE WHEN COALESCE(CAST(coins AS INTEGER), 0) > 2147483647 - ? THEN 2147483647 ELSE COALESCE(CAST(coins AS INTEGER), 0) + ? END, promo_count = CASE WHEN COALESCE(CAST(promo_count AS INTEGER), 0) >= 2147483647 THEN 2147483647 ELSE COALESCE(CAST(promo_count AS INTEGER), 0) + 1 END WHERE CAST(username AS TEXT) = ?", (amount, amount, username))  # Beta 96 CAST; Ciclo 10: clamp int4
            response_data['coins'] = _stored_coins(conn, username, new_coins)  # Beta 109 (300#132)
            response_data['message'] = f"+{amount} Camarcoins adicionadas com sucesso à sua conta!"

    promo_failures.clear(_promo_key)  # Beta 136 (500#226): acerto zera
    return jsonify(response_data)

def _mission_item_info(mission_id):
    """Item cosmético exclusivo ligado a uma missão (ou None)."""
    item = MISSION_ITEM_BY_MISSION.get(mission_id)
    if not item:
        return None
    name, _mission, rarity = MISSION_ITEMS[item]
    return {"id": item, "name": name, "rarity": rarity}


def _grant_mission_items(conn, username, mission_ids):
    """Entrega ao inventário os itens exclusivos das missões resgatadas. Devolve (novos, inventário)."""
    # Beta 78: a escrita era absoluta sem guarda — no PostgreSQL a trava
    # user:{username} do resgate não serializa contra o BEGIN IMMEDIATE
    # global do promo unlock_all (Beta 66), e o item do código sumia.
    # Agora o UPDATE só vale sobre o inventário lido; sem casar, relê e
    # refaz a união (mesmo padrão do promo).
    granted = []
    inventory = set()
    # Beta 80: eram 3 tentativas e, esgotadas, a função devolvia sucesso
    # sem ter gravado — o claim já estava marcado e o item se perdia em
    # silêncio com a resposta afirmando o contrário. Agora 10 tentativas
    # (como as demais liquidações) e retorno relido do banco.
    for _attempt in range(MISSION_ITEM_GRANT_WRITE_ATTEMPTS):
        row = conn.execute("SELECT inventory FROM users WHERE CAST(username AS TEXT) = ?", (username,)).fetchone()
        raw_inventory = row['inventory'] if row else '[]'
        inventory = parse_inventory(raw_inventory)
        granted = []
        for mission_id in mission_ids:
            info = _mission_item_info(mission_id)
            if info and info['id'] not in inventory:
                inventory.add(info['id'])
                granted.append(info)
        if not granted:
            return granted, sorted(inventory)
        updated = conn.execute(
            "UPDATE users SET inventory = ? WHERE CAST(username AS TEXT) = ? AND COALESCE(CAST(inventory AS TEXT), '') = COALESCE(?, '')",
            (json.dumps(sorted(inventory)), username, _as_text(raw_inventory)))  # Beta 95: inventário BLOB nunca casava a guarda
        if updated.rowcount == 1:
            # Beta 133 (500#331): devolve o inventario RELIDO, nao o
            # calculado — escrita concorrente absoluta entre o UPDATE
            # e a resposta apagava o item e a resposta afirmava o
            # contrario (claim consumido, item perdido).
            fresh = conn.execute("SELECT inventory FROM users WHERE CAST(username AS TEXT) = ?", (username,)).fetchone()
            real_inventory = parse_inventory(fresh['inventory']) if fresh else set()
            granted = [info for info in granted if info['id'] in real_inventory]
            return granted, sorted(real_inventory)
    row = conn.execute("SELECT inventory FROM users WHERE CAST(username AS TEXT) = ?", (username,)).fetchone()
    inventory = parse_inventory(row['inventory']) if row else set()
    granted = [info for info in granted if info['id'] in inventory]
    return granted, sorted(inventory)


_STUDY_PUZZLE_THEMES = None

def _study_puzzle_themes():
    """Mapa id -> tema dos problemas de Estudos, lido do arquivo servido ao cliente."""
    global _STUDY_PUZZLE_THEMES
    if _STUDY_PUZZLE_THEMES is None:
        path = os.path.join(os.path.dirname(__file__), '..', 'static', 'capybara-puzzles.js')
        try:
            raw = open(path, encoding='utf-8').read().strip()
            puzzles = json.loads(raw.removeprefix('window.CAPYBARA_PUZZLES = ').removesuffix(';'))
            _STUDY_PUZZLE_THEMES = {p['id']: p['theme'] for p in puzzles}
        except (OSError, ValueError, KeyError, TypeError) as exc:
            # Beta 109 (300#135): nao cacheia a falha (proxima chamada tenta
            # de novo) e registra — antes {} ficava para sempre sem log.
            logger.warning('temas de estudos ilegíveis: %s', exc)
            return {}
    return _STUDY_PUZZLE_THEMES


_GAMBIT_EXERCISE_THEMES = None

def _gambit_exercise_themes():
    """Mapa id do exercício -> gambito, lido do arquivo servido ao cliente."""
    global _GAMBIT_EXERCISE_THEMES
    if _GAMBIT_EXERCISE_THEMES is None:
        path = os.path.join(os.path.dirname(__file__), '..', 'static', 'capybara-gambits.js')
        try:
            raw = open(path, encoding='utf-8').read().strip()
            gambits = json.loads(raw.removeprefix('window.CAPYBARA_GAMBITS = ').removesuffix(';'))
            _GAMBIT_EXERCISE_THEMES = {
                exercise['id']: gambit['id']
                for gambit in gambits for exercise in gambit['exercises']
            }
        except (OSError, ValueError, KeyError, TypeError) as exc:
            # Beta 109 (300#135): nao cacheia a falha (proxima chamada tenta
            # de novo) e registra — antes {} ficava para sempre sem log.
            logger.warning('temas de gambitos ilegíveis: %s', exc)
            return {}
    return _GAMBIT_EXERCISE_THEMES


def _study_owner_mismatch(username, declared):
    """Ciclo 7 (Estudos multi-aba P1-1, lado servidor): dono
    declarado pelo cliente x dono da sessao.

    O cookie e do navegador, nao da aba: aba velha de outra conta
    postava/buscava progresso creditado a sessao atual. Contrato
    novo p/ o front: declarar o dono em toda chamada de sync —
    POST /studies/progress e /studies/learning-progress com
    {"username": "<dono da tela>"} no corpo; GETs com
    ?username=<dono> (ou header X-Capybara-Owner). Se o declarado
    divergir da sessao, 409 tratavel code=session_owner_mismatch
    e NADA le/grava — front nao marca ack, para de sincronizar e
    avisa sessao trocada. Cliente antigo que nao declara (campo
    ausente/vazio) segue no comportamento atual (compatibilidade);
    declarado nao-texto e divergencia (fail-closed). Comparacao
    sem caixa/espacos: nick e unico em minusculas no cadastro.
    Nao devolve o username da sessao (sem vazar a conta nova p/
    a aba velha)."""
    if declared is None:
        return None
    if isinstance(declared, str) and not declared.strip():
        return None
    # Ciclo 11 (adversarial P3): username_fold (casefold), nao lower
    # — conta 'ßrei' declarando 'SSREI' (grafia que o login aceita)
    # levava 409 de sessao trocada sem troca nenhuma.
    if (not isinstance(declared, str)
            or username_fold(declared.strip())
            != username_fold(username.strip())):
        return jsonify({
            "error": "Sessão trocada em outra aba; recarregue a página.",
            "code": "session_owner_mismatch",
            "success": False,
        }), 409
    return None


def _declared_study_owner(data=None):
    """Dono declarado: corpo (POST) > query (GET) > header."""
    if isinstance(data, dict) and 'username' in data:
        return data.get('username')
    if 'username' in request.args:
        return request.args.get('username')
    return request.headers.get('X-Capybara-Owner')


@user_bp.route('/studies/progress', methods=['GET'])
@rate_limit(max_requests=STUDY_PROGRESS_RATE_LIMIT,
            window_seconds=STUDY_MISSIONS_RATE_WINDOW_SECONDS)
def get_study_progress():
    """Beta 136 (500#336): progresso de Estudos volta em outro
    aparelho — antes so havia POST e o cliente lia so o
    localStorage (trocar de celular zerava a tela). Devolve os ids
    gravados da propria conta; o cliente faz uniao com o local. Acesso: logado (so o progresso da propria conta)."""
    username = session.get('username') or ''
    if not username:
        return jsonify({"error": "Não autenticado."}), 401
    _mismatch = _study_owner_mismatch(username, _declared_study_owner())
    if _mismatch:
        return _mismatch
    with get_db() as conn:
        # Juiz 2 (4): crianca sem consentimento vigente nao le nem
        # grava progresso de Estudos no servidor (local_only).
        _state = _legal_account_state(
            conn, username,
            session_locked=bool(session.get('kids_lock_active')))
        if _state and not _kids_sync_allowed(_state):
            return jsonify({"solved_ids": [], "gambit_ids": [],
                            "fast_ids": [], "local_only": True})
        rows = conn.execute(
            "SELECT CAST(puzzle_id AS TEXT) AS pid FROM study_solved "
            "WHERE CAST(username AS TEXT) = ?", (username,)).fetchall()
    solved, gambits, fast = [], [], []
    for row in rows:
        pid = _as_text(row['pid'])
        if pid.startswith(('kids:', 'abc:')):
            continue  # Beta 289: progresso Kids/ABC tem rota propria
        if pid.endswith(STUDY_FAST_SUFFIX):
            fast.append(pid[:-len(STUDY_FAST_SUFFIX)])
        elif pid.startswith('gambit:') or pid in _gambit_exercise_themes():
            gambits.append(pid)
        else:
            solved.append(pid)
    return jsonify({"solved_ids": sorted(set(solved)),
                    "gambit_ids": sorted(set(gambits)),
                    "fast_ids": sorted(set(fast))})


@user_bp.route('/studies/progress', methods=['POST'])
@rate_limit(max_requests=STUDY_PROGRESS_RATE_LIMIT,
            window_seconds=STUDY_MISSIONS_RATE_WINDOW_SECONDS)
def sync_study_progress():
    """Sincroniza os problemas resolvidos e atualiza as missões de Estudos. Acesso: logado (so o progresso da propria conta)."""
    username = session.get('username') or ''
    if not username:
        return jsonify({"error": "Não autenticado."}), 401
    data = _json_dict(request.get_json(silent=True))  # Beta 96: corpo nao-objeto nao e 500
    _mismatch = _study_owner_mismatch(username, _declared_study_owner(data))
    if _mismatch:
        return _mismatch
    solved_ids = data.get('solved_ids') or []
    gambit_ids = data.get('gambit_ids') or []
    fast_ids = data.get('fast_ids') or []
    if (not isinstance(solved_ids, list)
            or len(solved_ids) > STUDY_MAX_SOLVED_IDS_PER_SYNC
            or not isinstance(gambit_ids, list)
            or len(gambit_ids) > STUDY_MAX_GAMBIT_IDS_PER_SYNC
            or not isinstance(fast_ids, list)
            or len(fast_ids) > STUDY_MAX_FAST_IDS_PER_SYNC):
        return jsonify({"error": "Progresso de Estudos inválido."}), 400
    themes_by_id = _study_puzzle_themes()
    valid = []
    seen = set()
    for puzzle_id in solved_ids:
        if isinstance(puzzle_id, str) and puzzle_id in themes_by_id and puzzle_id not in seen:
            seen.add(puzzle_id)
            valid.append((username, puzzle_id, themes_by_id[puzzle_id]))
    gambit_themes_by_id = _gambit_exercise_themes()
    for exercise_id in gambit_ids:
        if isinstance(exercise_id, str) and exercise_id in gambit_themes_by_id and exercise_id not in seen:
            seen.add(exercise_id)
            valid.append((username, exercise_id,
                          GAMBIT_THEME_PREFIX + gambit_themes_by_id[exercise_id]))
    # Problemas resolvidos em até 15s contam para as missões contra o tempo.
    # Beta 72 (mitigação, sem quebrar o cliente atual): fast_ids precisa
    # ser subconjunto dos solved_ids enviados ou já gravados — antes dava
    # para declarar "rápido" problema nunca resolvido. A validação do
    # lance no servidor continua pendência de desenho (o cliente ainda
    # autodeclara a resolução; o teto abaixo limita o estrago por vez).
    sent_solved = {puzzle_id for _u, puzzle_id, _t in valid}
    fast_candidates = []
    for puzzle_id in fast_ids:
        if (isinstance(puzzle_id, str) and puzzle_id in themes_by_id
                and puzzle_id + STUDY_FAST_SUFFIX not in seen):
            seen.add(puzzle_id + STUDY_FAST_SUFFIX)
            fast_candidates.append(puzzle_id)
    # Beta 173 (300#100): temas/gambitos contados vem das constantes
    # do topo (mesma ordem das listas locais de antes).
    study_themes = STUDY_THEMES
    gambit_ids_all = GAMBIT_IDS_ALL
    with get_db() as conn:
        conn.execute("BEGIN IMMEDIATE")
        # Beta 115: mesma trava do reset/delete e conta precisa existir
        # (sync concorrente ao delete gravava estudos/missoes fantasmas
        # herdaveis por recadastro com o mesmo username).
        begin_scoped_transaction(conn, f"user:{username}")
        if not conn.execute("SELECT 1 FROM users WHERE CAST(username AS TEXT) = ?",
                            (username,)).fetchone():
            return jsonify({"error": "Conta não encontrada."}), 404
        _state = _legal_account_state(
            conn, username,
            session_locked=bool(session.get('kids_lock_active')))
        if _state and not _kids_sync_allowed(_state):
            return jsonify({"solved_ids": [], "gambit_ids": [],
                            "fast_ids": [], "local_only": True,
                            "success": True})
        # Beta 116 (S10): CAST + decodificar — puzzle_id em BLOB não
        # casava o já-registrado, entrava como novo e contava 2x.
        # Beta 289 (300#137 parcial): a leitura era de TODOS os
        # resolvidos da conta a cada sync; so os candidatos desta
        # sincronizacao importam (novo x ja gravado, fast subconjunto),
        # entao a consulta vai escopada neles. As contagens por tema
        # seguem agregadas no SQL, como antes.
        _candidate_ids = sorted({pid for _u, pid, _t in valid}
                                | set(fast_candidates)
                                | {pid + STUDY_FAST_SUFFIX
                                   for pid in fast_candidates})
        already_recorded = set()
        if _candidate_ids:
            already_recorded = {_as_text(row['puzzle_id']) for row in conn.execute(
                "SELECT puzzle_id FROM study_solved "
                "WHERE CAST(username AS TEXT) = ? "
                f"AND CAST(puzzle_id AS TEXT) IN ({sql_placeholders(len(_candidate_ids))})",
                (username, *_candidate_ids)).fetchall()}
        for puzzle_id in fast_candidates:
            if puzzle_id in sent_solved or puzzle_id in already_recorded:
                valid.append((username, puzzle_id + STUDY_FAST_SUFFIX, 'study_fast'))
        # Beta 72: teto de IDs NOVOS por requisição (ressincronizar os já
        # gravados segue ilimitado). 300 não quebra o uso legítimo — os
        # testes/cliente sincronizam ~100-150 por vez — e impede declarar
        # os 3.000 problemas de uma só vez.
        new_ids = [puzzle_id for _u, puzzle_id, _t in valid
                   if puzzle_id not in already_recorded]
        if len(new_ids) > STUDY_MAX_NEW_IDS_PER_SYNC:
            return jsonify({
                "error": "Progresso de Estudos grande demais para uma "
                         f"sincronização (máximo de {STUDY_MAX_NEW_IDS_PER_SYNC} "
                         "problemas novos por vez)."
            }), 400
        # Beta 289 (500#335): teto diario (ver constantes). Conta o que
        # entrou nas ultimas 24 h pelo carimbo do servidor (janela
        # fechada com tolerancia de relogio, como nas guerras); linhas
        # Kids/ABC nao consomem o teto de Estudos.
        if new_ids:
            _today = conn.execute(
                "SELECT COUNT(*) AS n, "
                "SUM(CASE WHEN CAST(theme AS TEXT) = 'study_fast' THEN 1 ELSE 0 END) AS fast_n "
                "FROM study_solved WHERE CAST(username AS TEXT) = ? "
                "AND LOWER(CAST(theme AS TEXT)) NOT LIKE 'kids:%' "  # Ciclo 9 P3: LIKE do PG e case-sensitive; LOWER iguala ao SQLite (tema 'KIDS:3' nao consome teto nos dois)
                "AND CAST(theme AS TEXT) != 'abc' "
                "AND CAST(solved_at AS TEXT) BETWEEN datetime('now', '-1 day') "
                "AND datetime('now', '+5 minutes')", (username,)).fetchone()
            _new_fast = sum(1 for pid in new_ids
                            if pid.endswith(STUDY_FAST_SUFFIX))
            if (_safe_int(_today['n']) + len(new_ids) > STUDY_MAX_NEW_IDS_PER_DAY
                    or _safe_int(_today['fast_n']) + _new_fast
                    > STUDY_MAX_NEW_FAST_PER_DAY):
                # Ciclo 8: teto distinguivel do payload invalido.
                # remaining = vagas totais de IDs novos na janela
                # (fast conta nas duas: entra no total e no teto
                # proprio); fast_remaining = vagas so de ':fast'.
                # O lote inteiro segue recusado (nada grava); quem
                # re-fatia p/ caber e o front novo, com estes numeros.
                return jsonify({
                    "error": "Progresso de Estudos inválido.",
                    "code": "study_daily_limit",
                    "success": False,
                    "remaining": max(
                        0, STUDY_MAX_NEW_IDS_PER_DAY
                        - _safe_int(_today['n'])),
                    "fast_remaining": max(
                        0, STUDY_MAX_NEW_FAST_PER_DAY
                        - _safe_int(_today['fast_n'])),
                }), 400
        conn.executemany(
            "INSERT OR IGNORE INTO study_solved (username, puzzle_id, theme) VALUES (?, ?, ?)", valid)
        # Beta 294: problemas NOVOS de hoje contam pras missoes do dia
        # (delta real do sync, nunca o total acumulado).
        _new_study = sum(1 for _u, pid, theme in valid
                         if pid not in already_recorded
                         and not str(theme).startswith(GAMBIT_THEME_PREFIX)
                         and theme != 'study_fast')
        _new_gambit = sum(1 for _u, pid, theme in valid
                          if pid not in already_recorded
                          and str(theme).startswith(GAMBIT_THEME_PREFIX))
        add_daily_progress(conn, username,
                           {'study_solved': _new_study,
                            'gambit_solved': _new_gambit})
        # Beta 119 (guarda via CAST) + Beta 300 (1 consulta em lote):
        # ver _insert_missions_missing.
        _insert_missions_missing(conn, username)
        counts = {theme: 0 for theme in study_themes}
        gambit_counts = {gambit_id: 0 for gambit_id in gambit_ids_all}
        for row in conn.execute(
                # Beta 116 (S10): agrupa pelo tema decodificado e conta
                # puzzle_id distinto decodificado (linha BLOB + linha
                # texto do mesmo problema são um só).
                "SELECT CAST(theme AS TEXT) AS theme, "
                "COUNT(DISTINCT CAST(puzzle_id AS TEXT)) AS n FROM study_solved "
                "WHERE CAST(username AS TEXT) = ? GROUP BY CAST(theme AS TEXT)",
                (username,)).fetchall():
            _theme = _as_text(row['theme'])  # Beta 100: theme em BLOB derrubava o sync com 500 (startswith)
            if _theme in counts:
                counts[_theme] += _safe_int(row['n'])
            elif (_theme and _theme.startswith(GAMBIT_THEME_PREFIX)
                  and _theme[len(GAMBIT_THEME_PREFIX):] in gambit_counts):  # Beta 80: theme NULL não derruba o sync de Estudos
                gambit_counts[_theme[len(GAMBIT_THEME_PREFIX):]] += _safe_int(row['n'])
        computed = {
            'study_solved': sum(counts.values()),
            'study_mate': counts['mate1'] + counts['mate2'] + counts['mate3'],
            'study_each_theme': min(counts.values()) if counts else 0,
        }
        for theme in study_themes:
            computed[f'study_{theme}'] = counts[theme]
        computed['study_fast'] = conn.execute(
            "SELECT COUNT(DISTINCT CAST(puzzle_id AS TEXT)) AS n FROM study_solved "
            "WHERE CAST(username AS TEXT) = ? AND CAST(theme AS TEXT) = 'study_fast'",
            (username,)).fetchone()['n']  # Beta 116 (S10)
        computed['gambit_solved'] = sum(gambit_counts.values())
        computed['gambit_each'] = min(gambit_counts.values()) if gambit_counts else 0
        for gambit_id in gambit_ids_all:
            computed[f'gambit_{gambit_id}'] = gambit_counts[gambit_id]
        # Beta 116 (S10): mission_id é inteiro; em BLOB/texto ('41')
        # normaliza para int, senão a missão some do mapa e não cura.
        def _mission_key(value):
            if isinstance(value, int) and not isinstance(value, bool):
                return value
            text = _as_text(value).strip()
            # Ciclo 14 (carona adversarial): isdigit()+int() sem
            # guarda — mission_id sujo com digito Unicode (U+00B2)
            # ou gigante levantava ValueError; vira chave suja que
            # nao casa missao nenhuma, como outro lixo.
            digits = text[1:] if text.startswith('-') else text
            if digits.isascii() and digits.isdigit() \
                    and len(digits) <= 18:
                return int(text)
            return text
        rows = {
            _mission_key(row['mission_id']): row for row in conn.execute(
                "SELECT mission_id, progress, completed FROM missions WHERE CAST(username AS TEXT) = ?",
                (username,)).fetchall()
        }
        newly_completed = []
        for mission_id, _title, target, _reward, _difficulty, event_key in MISSION_DEFINITIONS:
            if event_key not in computed:
                continue
            current = rows.get(mission_id)
            if not current:
                continue
            progress = min(target, computed[event_key])
            completed = int(bool(_safe_int(current['completed'])) or progress >= target)
            # Beta 72: progress/completed em texto não quebram a comparação.
            # Beta 86: escrita guardada pelos valores lidos (CAST casa texto
            # podre) e o prêmio só sai com rowcount == 1 — syncs simultâneos
            # não duplicam mission_awards (mesmo padrão da Beta 65).
            if progress != _safe_int(current['progress']) or completed != _safe_int(current['completed']):
                updated = conn.execute(
                    "UPDATE missions SET progress = ?, completed = ? WHERE CAST(username AS TEXT) = ? AND CAST(mission_id AS TEXT) = ? "
                    "AND COALESCE(CAST(progress AS INTEGER), 0) = ? AND COALESCE(CAST(completed AS INTEGER), 0) = ?",  # Beta 115: NULL nao trava a missao
                    (progress, completed, username, str(mission_id),  # Beta 116: CAST compara texto
                     _safe_int(current['progress']), _safe_int(current['completed'])))
                if updated.rowcount != 1:
                    continue
            if completed and not _safe_int(current['completed']):
                newly_completed.append(mission_id)
                conn.execute(
                    "INSERT INTO mission_awards (username, mission_id, game_id) VALUES (?, ?, NULL)",
                    (username, mission_id))
    return jsonify({
        "success": True,
        "solved": computed['study_solved'],
        "by_theme": counts,
        "gambit_solved": computed['gambit_solved'],
        "by_gambit": gambit_counts,
        "newly_completed": newly_completed,
    })



# Beta 289 (fila Kids/ABC): progresso do Modo Kids e do ABC do Xadrez
# sincronizado na conta -- antes vivia so no localStorage do aparelho
# (trocar de celular zerava estrelas e checks). Guardado em
# study_solved com prefixo proprio ('kids:<fase>', 'abc:<capitulo>',
# tema 'kids'/'abc'; estrelas do Kids no tema 'kids:<0-3>'), sem
# tabela nova e sem tocar nas contagens de Estudos (temas fora das
# listas contadas). Validacao fechada: so IDs da whitelist abaixo
# (espelho de LESSONS/CHAPTERS dos JS), estrelas inteiras 0..3, listas
# com teto; a fusao e uniao/maximo (progresso nunca regride nem e
# apagado pelo cliente). Reset de conta preserva, como ja preserva
# study_solved; exclusao de conta apaga junto. Sem mensagem nova do
# servidor (reusa as de Estudos, ja traduzidas).
LEARNING_KIDS_LESSONS = ('pawn', 'knight', 'rook', 'bishop', 'queen',
                         'king', 'check', 'mate', 'memory')
LEARNING_ABC_CHAPTERS = ('board', 'pawn', 'rook', 'knight', 'bishop',
                         'queen', 'king', 'mate', 'castling', 'enpassant',
                         'promotion', 'values', 'openings', 'fork', 'pin',
                         'skewer', 'scholarsmate', 'defend', 'endgame',
                         'notation', 'clock')
LEARNING_PROGRESS_LIST_MAX = 64  # teto defensivo das listas recebidas


def _learning_progress_payload(conn, username):
    """Le o progresso Kids/ABC gravado (linhas podres sao ignoradas)."""
    kids_done, kids_stars, abc_done = [], {}, []
    for row in conn.execute(
            "SELECT CAST(puzzle_id AS TEXT) AS pid, CAST(theme AS TEXT) AS theme "
            "FROM study_solved WHERE CAST(username AS TEXT) = ? "
            "AND (CAST(puzzle_id AS TEXT) LIKE 'kids:%' "
            "OR CAST(puzzle_id AS TEXT) LIKE 'abc:%')", (username,)).fetchall():
        pid, theme = _as_text(row['pid']), _as_text(row['theme'])
        if pid.startswith('kids:') and pid[5:] in LEARNING_KIDS_LESSONS:
            if pid[5:] not in kids_done:
                kids_done.append(pid[5:])
            # Ciclo 3 (caça nova 2): memoria sincroniza o done, mas
            # estrela dela nao entra em kids_stars (nem legado gravado).
            stars = _safe_int(theme[5:], 0) if theme.startswith('kids:') else 0
            if pid[5:] != 'memory' and 0 < stars <= 3:
                kids_stars[pid[5:]] = max(kids_stars.get(pid[5:], 0), stars)
        elif pid.startswith('abc:') and pid[4:] in LEARNING_ABC_CHAPTERS:
            if pid[4:] not in abc_done:
                abc_done.append(pid[4:])
    return {"kids": {"done": sorted(kids_done), "stars": kids_stars},
            "abc": {"done": sorted(abc_done)}}


@user_bp.route('/studies/learning-progress', methods=['GET'])
@rate_limit(max_requests=STUDY_PROGRESS_RATE_LIMIT,
            window_seconds=STUDY_MISSIONS_RATE_WINDOW_SECONDS)
def get_learning_progress():
    """Progresso Kids/ABC da propria conta. Acesso: logado."""
    username = session.get('username') or ''
    if not username:
        return jsonify({"error": "Não autenticado."}), 401
    _mismatch = _study_owner_mismatch(username, _declared_study_owner())
    if _mismatch:
        return _mismatch
    with get_db() as conn:
        # Rodada 354/355: crianca/kids_lock sem consentimento
        # vigente nao sincroniza: progresso fica so no aparelho
        # (nem le o que ja estava no servidor).
        _state = _legal_account_state(
            conn, username,
            session_locked=bool(session.get('kids_lock_active')))
        if _state and not _kids_sync_allowed(_state):
            return jsonify({"kids": {"done": [], "stars": {}},
                            "abc": {"done": []},
                            "local_only": True})
        return jsonify(_learning_progress_payload(conn, username))


@user_bp.route('/studies/learning-progress', methods=['POST'])
@rate_limit(max_requests=STUDY_PROGRESS_RATE_LIMIT,
            window_seconds=STUDY_MISSIONS_RATE_WINDOW_SECONDS)
def sync_learning_progress():
    """Funde (uniao/maximo) o progresso Kids/ABC enviado. Acesso: logado."""
    username = session.get('username') or ''
    if not username:
        return jsonify({"error": "Não autenticado."}), 401
    data = _json_dict(request.get_json(silent=True))
    _mismatch = _study_owner_mismatch(username, _declared_study_owner(data))
    if _mismatch:
        return _mismatch
    kids = data.get('kids') if isinstance(data.get('kids'), dict) else {}
    abc = data.get('abc') if isinstance(data.get('abc'), dict) else {}
    kids_done = kids.get('done') or []
    kids_stars = kids.get('stars') if isinstance(kids.get('stars'), dict) else {}
    abc_done = abc.get('done') or []
    if (not isinstance(kids_done, list) or not isinstance(abc_done, list)
            or len(kids_done) > LEARNING_PROGRESS_LIST_MAX
            or len(abc_done) > LEARNING_PROGRESS_LIST_MAX
            or len(kids_stars) > LEARNING_PROGRESS_LIST_MAX):
        return jsonify({"error": "Progresso de Estudos inválido."}), 400
    # So whitelist entra; estrela valida e inteiro (bool fora) 0..3.
    wanted = {}
    for lesson in kids_done:
        if isinstance(lesson, str) and lesson in LEARNING_KIDS_LESSONS:
            wanted[f'kids:{lesson}'] = 0
    for lesson, stars in kids_stars.items():
        # Ciclo 3 (caça nova 2): estrela da memoria nao grava.
        if (isinstance(lesson, str) and lesson in LEARNING_KIDS_LESSONS
                and lesson != 'memory'
                and isinstance(stars, int) and not isinstance(stars, bool)
                and 0 <= stars <= 3):
            wanted[f'kids:{lesson}'] = max(wanted.get(f'kids:{lesson}', 0), stars)
    abc_wanted = {f'abc:{ch}' for ch in abc_done
                  if isinstance(ch, str) and ch in LEARNING_ABC_CHAPTERS}
    with get_db() as conn:
        conn.execute("BEGIN IMMEDIATE")
        begin_scoped_transaction(conn, f"user:{username}")
        if not conn.execute("SELECT 1 FROM users WHERE CAST(username AS TEXT) = ?",
                            (username,)).fetchone():
            return jsonify({"error": "Conta não encontrada."}), 404
        _state = _legal_account_state(
            conn, username,
            session_locked=bool(session.get('kids_lock_active')))
        if _state and not _kids_sync_allowed(_state):
            return jsonify({"kids": {"done": [], "stars": {}},
                            "abc": {"done": []},
                            "local_only": True})
        current = _learning_progress_payload(conn, username)
        for pid, stars in wanted.items():
            lesson = pid[5:]
            best = max(stars, current['kids']['stars'].get(lesson, 0))
            conn.execute(
                "INSERT INTO study_solved (username, puzzle_id, theme) "
                "VALUES (?, ?, ?) ON CONFLICT(username, puzzle_id) "
                "DO UPDATE SET theme = excluded.theme",
                (username, pid, f'kids:{best}'))
        for pid in abc_wanted:
            conn.execute(
                "INSERT OR IGNORE INTO study_solved (username, puzzle_id, theme) "
                "VALUES (?, ?, 'abc')", (username, pid))
        return jsonify(_learning_progress_payload(conn, username))


@user_bp.route('/missions', methods=['GET'])
@rate_limit(max_requests=MISSION_LIST_RATE_LIMIT,
            window_seconds=STUDY_MISSIONS_RATE_WINDOW_SECONDS)
def list_missions():
    """Missoes da conta com progresso e resgates. Acesso: logado (so as proprias)."""
    username = session.get('username') or ''
    if not username:
        return jsonify({"error": "Não autenticado.", "missions": []}), 401

    # Ciclo 2: badge do menu (poll de 12 s) nao baixa a lista inteira
    # (~18,7 KB): contagem leve somente-leitura, espelhando a lista —
    # rating_peak conta pelo rating atual mesmo sem linha semeada.
    # Ciclo 3 (P10 + conhecido): badge = TUDO resgatavel — classicas
    # + missoes do dia de hoje + diplomas concluidos nao resgatados
    # (antes diaria/diploma prontos davam badge 0). Mesma conta do
    # Coletar tudo (claim_all), p/ badge zerar depois de coletar.
    if request.args.get('badge') == '1':
        # Ciclo 4: badge era 11 SQL/poll (rating lido 2x, missoes,
        # diaria, diplomas 6+claims). Agora rating+missoes+diaria+
        # claims vem num UNION ALL rotulado e os diplomas reusam
        # rating/claims ja lidos (known_rating/claimed_keys):
        # auth 1 + UNION 1 + metricas 3 = 5 SQL, mesma conta.
        # Valores numericos viajam como TEXTO p/ o saneamento em
        # Python ser o mesmo de antes (_safe_int nas classicas e
        # int() com fallback na diaria, como daily_payload).
        with get_db() as badge_conn:
            badge_rating = 0
            badge_rows = {}
            _daily_rows = {}
            _claimed_keys = set()
            _gifts_pending = 0
            _seals_unseen = 0
            for _r in badge_conn.execute(
                    "SELECT 'rating' AS kind, CAST(NULL AS TEXT) AS k, "
                    "CAST(rating AS TEXT) AS a, CAST(NULL AS TEXT) AS b, "
                    "CAST(NULL AS TEXT) AS c FROM (SELECT rating FROM users "
                    "WHERE CAST(username AS TEXT) = ? LIMIT 1) AS _badge_user "
                    "UNION ALL "
                    "SELECT 'mission', CAST(mission_id AS TEXT), "
                    "CAST(progress AS TEXT), CAST(completed AS TEXT), "
                    "CAST(claimed AS TEXT) FROM missions "
                    "WHERE CAST(username AS TEXT) = ? "
                    "UNION ALL "
                    "SELECT 'daily', CAST(mission_key AS TEXT), "
                    "CAST(progress AS TEXT), CAST(claimed AS TEXT), "
                    "CAST(NULL AS TEXT) FROM daily_missions "
                    "WHERE CAST(username AS TEXT) = ? "
                    "AND CAST(day AS TEXT) = ? "
                    "UNION ALL "
                    "SELECT 'claim', CAST(diploma_key AS TEXT), "
                    "CAST(NULL AS TEXT), CAST(NULL AS TEXT), "
                    "CAST(NULL AS TEXT) FROM diploma_claims "
                    "WHERE CAST(username AS TEXT) = ? "
                    # Beta 349: parcelas p/ badge de cada lugar na
                    # MESMA consulta/poll (presente espelha o sino:
                    # amigo pendente no TTL, remetente existe, sem
                    # bloqueio; Administracao pendente nao expirado;
                    # titulo nao visto = seen_at NULL).
                    "UNION ALL "
                    "SELECT 'gifts', CAST(COUNT(*) AS TEXT), "
                    "CAST(NULL AS TEXT), CAST(NULL AS TEXT), "
                    "CAST(NULL AS TEXT) FROM gift_requests "
                    "WHERE CAST(recipient AS TEXT) = ? "
                    "AND CAST(status AS TEXT) = 'pending' "
                    "AND CAST(created_at AS TEXT) >= datetime('now', '-7 days') "
                    "AND CAST(created_at AS TEXT) <= datetime('now', '+1 day') "
                    "AND EXISTS (SELECT 1 FROM users "
                    "WHERE CAST(users.username AS TEXT) = "
                    "CAST(gift_requests.sender AS TEXT)) "
                    "AND NOT EXISTS (SELECT 1 FROM user_blocks "
                    "WHERE (CAST(blocker AS TEXT) = CAST(gift_requests.recipient AS TEXT) "
                    "AND CAST(blocked AS TEXT) = CAST(gift_requests.sender AS TEXT)) "
                    "OR (CAST(blocker AS TEXT) = CAST(gift_requests.sender AS TEXT) "
                    "AND CAST(blocked AS TEXT) = CAST(gift_requests.recipient AS TEXT))) "
                    "UNION ALL "
                    "SELECT 'gifts', CAST(COUNT(*) AS TEXT), "
                    "CAST(NULL AS TEXT), CAST(NULL AS TEXT), "
                    "CAST(NULL AS TEXT) FROM player_gifts "
                    "WHERE CAST(recipient AS TEXT) = ? "
                    "AND CAST(status AS TEXT) = 'pending' "
                    "AND (CAST(expires_at AS TEXT) = '' "
                    "OR CAST(expires_at AS TEXT) >= datetime('now')) "
                    "UNION ALL "
                    "SELECT 'seals_unseen', CAST(COUNT(*) AS TEXT), "
                    "CAST(NULL AS TEXT), CAST(NULL AS TEXT), "
                    "CAST(NULL AS TEXT) FROM achievements "
                    "WHERE CAST(username AS TEXT) = ? "
                    "AND seen_at IS NULL "
                    "AND CAST(seal AS TEXT) IN ("
                    + ', '.join(f"'{seal}'" for seal in sorted(BOT_SEALS))
                    + ")",
                    (username, username, username,
                     server_today().isoformat(), username,
                     username, username, username)):
                if _r['kind'] == 'rating':
                    badge_rating = _safe_int(_r['a'])
                elif _r['kind'] == 'mission':
                    badge_rows[_safe_int(_r['k'])] = _r
                elif _r['kind'] == 'daily':
                    _daily_rows[_as_text(_r['k'])] = _r
                elif _r['kind'] == 'claim':
                    _claimed_keys.add(_r['k'])
                elif _r['kind'] == 'gifts':
                    _gifts_pending += max(0, _safe_int(_r['k']))
                elif _r['kind'] == 'seals_unseen':
                    _seals_unseen += max(0, _safe_int(_r['k']))
            _feature_metrics = feature_metrics(badge_conn, username)
            missions_ready = 0
            for mission in MISSION_DEFINITIONS:
                row = badge_rows.get(mission.id)
                claimed = row is not None and _safe_int(row['c']) >= 1
                completed = (row is not None and (
                    _safe_int(row['b']) >= 1
                    or _safe_int(row['a']) >= mission.target)) or (
                    mission.event_key == 'rating_peak'
                    and badge_rating >= mission.target) or (
                    mission.event_key in FEATURE_EVENTS
                    and _feature_metrics.get(mission.event_key, 0)
                    >= mission.target)
                if completed and not claimed:
                    missions_ready += 1
            daily_ready = 0
            for _key, _event, _target, _reward in daily_definitions():
                _drow = _daily_rows.get(_key)
                if _drow is None:
                    continue
                try:
                    _progress = int(_drow['a'] or 0)
                except (TypeError, ValueError):
                    _progress = 0
                try:
                    _dclaimed = 1 if int(_drow['b'] or 0) >= 1 else 0
                except (TypeError, ValueError):
                    _dclaimed = 0
                if _progress >= _target and not _dclaimed:
                    daily_ready += 1
            diplomas_ready = sum(
                1 for d in diplomas_payload(
                    badge_conn, username, known_rating=badge_rating,
                    claimed_keys=_claimed_keys)
                if d['completed'] and not d['claimed'])
        # Beta 349: claimable intacto (Coletar tudo); parcelas p/
        # badge certo em cada lugar (diploma nao acende Missoes).
        return jsonify({
            "claimable": missions_ready + daily_ready + diplomas_ready,
            "missions": missions_ready,
            "daily": daily_ready,
            "diplomas": diplomas_ready,
            "gifts": _gifts_pending,
            "seals_unseen": _seals_unseen,
        })

    # Beta 135 (500#333): GET /missions nao chama ensure_classic_profile
    # — abrir a lista de missoes criava perfil classico + 2.133 bots
    # fantasma de quem nunca jogou Bermuda. A escrita propria abaixo
    # ja garante as linhas de missao; perfil/bots nascem no ranking/
    # matchmake Bermuda, como antes p/ quem joga.
    # Beta 120: pré-checagem somente-leitura — missões completas e
    # rating_peak já sincronizado não tomam trava de escrita no GET
    # (antes begin_scoped + INSERTs rodavam em toda abertura). Só
    # falta/stale entra no caminho de escrita abaixo, que relê tudo
    # sob a trava user:{username} do reset/delete (Beta 115).
    with get_db() as peek_conn:
        _peek_user = peek_conn.execute(
            "SELECT rating FROM users WHERE CAST(username AS TEXT) = ?",
            (username,)).fetchone()
        _peek_rating = _safe_int(_peek_user['rating']) if _peek_user else 0
        _peek_missions = {(_as_text(r['mission_id'])
                           if isinstance(r['mission_id'], (str, bytes))
                           else str(r['mission_id'])): r
                          for r in peek_conn.execute(
            "SELECT mission_id, progress, completed FROM missions "
            "WHERE CAST(username AS TEXT) = ?", (username,))}
        # Beta 135 (500#333): sem conta nao escreve missao fantasma.
        _missions_need_write = bool(_peek_user) and (
            not {str(m.id) for m in MISSION_DEFINITIONS} <= set(_peek_missions) or \
            any(
                min(m[2], max(_safe_int(_peek_missions[str(m.id)]['progress']),
                              _peek_rating)) != _safe_int(_peek_missions[str(m.id)]['progress'])
                or int(bool(_safe_int(_peek_missions[str(m.id)]['completed']))
                       or _peek_rating >= m[2]) != _safe_int(_peek_missions[str(m.id)]['completed'])
                for m in MISSION_DEFINITIONS
                if m.event_key == 'rating_peak' and str(m.id) in _peek_missions))
    with get_db() as conn:
        if _missions_need_write:
            # Beta 115: mesma trava user:{username} do reset/delete — sem
            # ela, GET /missions concorrente ao reset lia o rating antigo e
            # gravava missoes rating_peak completadas na conta reiniciada.
            begin_scoped_transaction(conn, f"user:{username}")
            # Recompensa a cada 100 de rating recorde: o progresso guarda o
            # maior rating já visto, então cair depois não perde a conquista.
            user_row = conn.execute("SELECT rating FROM users WHERE CAST(username AS TEXT) = ?", (username,)).fetchone()
            # Beta 72: rating em texto/NULL não derruba a lista de missões.
            current_rating = _safe_int(user_row['rating']) if user_row else 0
            # Beta 119 (guarda via CAST) + Beta 300 (1 consulta em lote):
            # ver _insert_missions_missing.
            _insert_missions_missing(conn, username)
            # Beta 301 (latencia): as 16 missoes rating_peak eram lidas
            # uma a uma (16 SELECTs) logo apos a semeadura em lote da
            # Beta 300; agora 1 SELECT unico com IN sobre os ids das
            # definicoes rating_peak, relido sob esta trava (Beta 115).
            # A guarda via CAST segue a mesma do SELECT por linha
            # (gemea em BLOB/texto casa igual); com gemeas duplicadas
            # vale a primeira linha lida, como no fetchone anterior.
            # O UPDATE guardado por linha (Beta 65/89) e o premio so
            # com rowcount == 1 seguem iguais logo abaixo.
            _peak_ids = [m.id for m in MISSION_DEFINITIONS
                         if m.event_key == 'rating_peak']
            _peak_rows = {}
            if _peak_ids:
                _in_sql = ', '.join('CAST(? AS TEXT)' for _ in _peak_ids)
                for _peak_row in conn.execute(
                        "SELECT mission_id, progress, completed FROM missions "
                        f"WHERE CAST(username AS TEXT) = ? AND CAST(mission_id AS TEXT) IN ({_in_sql})",
                        (username, *_peak_ids)):
                    _peak_rows.setdefault(_safe_int(_peak_row['mission_id']), _peak_row)
            for mission_id, _title, target, _reward, _difficulty, event_key in MISSION_DEFINITIONS:
                if event_key != 'rating_peak':
                    continue
                row = _peak_rows.get(mission_id)
                if row is None:
                    # _insert_missions_missing acabou de rodar nesta
                    # transacao, entao a linha existe; se uma definicao
                    # futura nao semear, pular vale mais que derrubar a
                    # lista inteira (mesma postura da Beta 72).
                    continue
                progress = min(target, max(_safe_int(row['progress']), current_rating))
                completed = int(bool(_safe_int(row['completed'])) or current_rating >= target)
                if progress != _safe_int(row['progress']) or completed != _safe_int(row['completed']):
                    # Beta 65: escrita guardada pela linha lida — duas leituras
                    # simultâneas da lista não registram a mesma conquista duas
                    # vezes no mission_awards.
                    # Beta 89: com progress/completed NULL a guarda crua
                    # (progress = NULL) nunca casava e a missão rating_peak
                    # ficava inconclusível para sempre. COALESCE+CAST espelha
                    # o sync de Estudos da Beta 86 (NULL vira 0 e a linha cura).
                    updated = conn.execute(
                        "UPDATE missions SET progress = ?, completed = ? "
                        "WHERE CAST(username AS TEXT) = ? AND CAST(mission_id AS TEXT) = CAST(? AS TEXT) "
                        "AND COALESCE(CAST(progress AS INTEGER), 0) = ? "
                        "AND COALESCE(CAST(completed AS INTEGER), 0) = ?",
                        (progress, completed, username, mission_id,
                         _safe_int(row['progress']), _safe_int(row['completed'])))
                    if updated.rowcount == 1 and completed and not _safe_int(row['completed']):
                        conn.execute(
                            "INSERT INTO mission_awards (username, mission_id, game_id) VALUES (?, ?, NULL)",
                            (username, mission_id))
        # Beta 352: progresso das missoes novas vem das tabelas
        # reais (retroativo, sem duplicar); so escreve o que mudou.
        if _peek_user:
            begin_scoped_transaction(conn, f"user:{username}")
            sync_feature_missions(conn, username)
        rows = conn.execute("SELECT mission_id, progress, completed, claimed FROM missions WHERE CAST(username AS TEXT) = ?", (username,)).fetchall()  # Beta 119
        # Beta 123: mission_id em BLOB (b'2') nao casava a chave int e a
        # missao concluida sumia do payload (mas seguia resgatavel).
        row_dict = {_safe_int(r['mission_id']): dict(r) for r in rows}
        # Onde cada missão foi conquistada (partida, adversário e resultado), para o jogador poder conferir.
        earned_notes = {}
        # Beta 72: só o ÚLTIMO prêmio de cada missão, filtrado no SQL —
        # antes lia o histórico inteiro e o dict sobrescrevia em Python.
        for award in conn.execute(
            """SELECT a.mission_id, a.awarded_at, g.white_user, g.black_user, g.winner, g.termination_reason
               FROM mission_awards a LEFT JOIN games g ON g.id = a.game_id
               WHERE CAST(a.username AS TEXT) = ?
                 AND a.id = (SELECT MAX(a2.id) FROM mission_awards a2
                             WHERE CAST(a2.username AS TEXT) = CAST(a.username AS TEXT)
                               AND CAST(a2.mission_id AS TEXT) = CAST(a.mission_id AS TEXT))""", (username,)
        ).fetchall():
            # Beta 85: mission_id em texto ('abc') derrubava as comparações
            # abaixo com TypeError — tela de missões em 500 permanente.
            award_mission_id = _safe_int(award['mission_id'])
            # Beta 109 (300#139): nota pelo event_key da definicao (sem faixa
            # magica de ids) e awarded_at decodificado (BLOB virava "b'...'").
            event_key = next((m.event_key for m in MISSION_DEFINITIONS
                              if m.id == award_mission_id), '')
            awarded_day = _as_text(award['awarded_at'])[:MISSION_EARNED_DAY_LENGTH]
            if event_key == 'study_fast':
                earned_notes[award_mission_id] = f"Conquistada contra o tempo · {awarded_day}"
            elif event_key == 'rating_peak':
                earned_notes[award_mission_id] = f"Conquistada pelo rating recorde · {awarded_day}"
            elif event_key.startswith('gambit'):
                earned_notes[award_mission_id] = f"Conquistada nos Gambitos · {awarded_day}"
            elif event_key.startswith('study'):
                earned_notes[award_mission_id] = f"Conquistada nos Estudos · {awarded_day}"
            elif _as_text(award['white_user']) and username in (
                    _as_text(award['white_user']), _as_text(award['black_user'])) \
                    and _as_text(award['winner']) in ('white', 'black', 'draw'):
                # Beta 101: BLOB mostrava b'alice'; Beta 128 (500#334):
                # award apontando p/ partida de terceiros vazava nome
                # e inventava "derrota"; vencedor inválido idem — omite.
                _aw = _as_text(award['white_user'])
                opponent = _as_text(award['black_user']) if _aw == username else _aw
                side = 'white' if _aw == username else 'black'
                outcome = 'vitória' if _as_text(award['winner']) == side else ('empate' if _as_text(award['winner']) == 'draw' else 'derrota')
                earned_notes[award_mission_id] = f"Conquistada contra {opponent} · {outcome} · {_as_text(award['awarded_at'])[:MISSION_EARNED_DAY_LENGTH]}"

    with get_db() as _daily_conn:
        _daily = daily_payload(_daily_conn, username)
        # Ciclo 7 (adversarial P2-4, lado servidor): resumo do
        # Coletar tudo na mesma resposta — classicas + diarias +
        # diplomas resgataveis, mesma conta do badge/claim_all
        # (antes o botao so olhava classicas: com so diaria/
        # diploma pronto ficava desabilitado e o total mentia).
        # reward = camarcoins; pentacoin de diploma lendario nao
        # entra (grant 1x por chave, claim_all devolve o saldo).
        # Espelha o badge: diploma que so fecha com o resgate da
        # diaria dentro do claim_all entra na coleta, nao aqui.
        _ready_classic = [
            m for m in MISSION_DEFINITIONS
            if _safe_int(row_dict.get(m.id, {}).get('claimed', 0)) < 1
            and (_safe_int(row_dict.get(m.id, {}).get('completed', 0)) >= 1
                 or _safe_int(row_dict.get(m.id, {}).get('progress', 0)) >= m.target
                 or (m.event_key == 'rating_peak'
                     and _peek_rating >= m.target))]
        _ready_daily = [d for d in _daily['missions']
                        if d['completed'] and not d['claimed']]
        _ready_diplomas = [
            d for d in diplomas_payload(
                _daily_conn, username, known_rating=_peek_rating)
            if d['completed'] and not d['claimed']]
        _claim_all_summary = {
            "count": (len(_ready_classic) + len(_ready_daily)
                      + len(_ready_diplomas)),
            "reward": (sum(m.reward for m in _ready_classic)
                       + sum(d['reward'] for d in _ready_daily)
                       + sum(d['reward'] for d in _ready_diplomas)),
            "classic_count": len(_ready_classic),
            "daily_count": len(_ready_daily),
            "diploma_count": len(_ready_diplomas),
        }
    return jsonify({"daily": _daily,
                    "claim_all_summary": _claim_all_summary,
                    "missions": [{
        "id": mission.id, "title": mission[1], "target": mission.target,
        "reward": mission.reward, "difficulty": mission[4],
        # Beta 72: progress/completed/claimed corrompidos viram número.
        "progress": min(_safe_int(row_dict.get(mission.id, {}).get('progress', 0)), mission.target),
        # Beta 121: flag corrompida normaliza p/ 0/1 no payload
        # (completed=2/claimed=-1 vazavam crus p/ a tela).
        "completed": 1 if _safe_int(row_dict.get(mission.id, {}).get('completed', 0)) >= 1 else 0,
        "claimed": 1 if _safe_int(row_dict.get(mission.id, {}).get('claimed', 0)) >= 1 else 0,
        "earned_note": earned_notes.get(mission.id, ""),
        "item": _mission_item_info(mission.id)
    } for mission in MISSION_DEFINITIONS]})


def _sanitize_mission_row(conn, username, mission_id, row):
    """Beta 139 (500#332): CAST SQL e _safe_int divergiam em texto
    corrompido ('1_0': CAST=1, _safe_int=0) — a pre-checagem liberava
    e a guarda do UPDATE recusava, missao irresgatavel para sempre.
    Sob a trava do usuario, normaliza progress/completed/claimed
    para o inteiro saneado antes das guardas (idempotente)."""
    if row is None:
        return
    # Beta 168 (300#51): as tres colunas sao garantidas pelo schema de
    # missions e selecionadas nas duas consultas que chamam daqui.
    clean = {k: _safe_int(row[k])
             for k in ('progress', 'completed', 'claimed')}
    if all(isinstance(row[k], int) and not isinstance(row[k], bool)
           for k in clean):
        return
    sets = ', '.join(f'{k} = ?' for k in clean)
    conn.execute(
        f"UPDATE missions SET {sets} WHERE CAST(username AS TEXT) = ? "
        "AND CAST(mission_id AS TEXT) = CAST(? AS TEXT)",
        (*clean.values(), username, mission_id))

@user_bp.route('/missions/claim', methods=['POST'])
@rate_limit(max_requests=MISSION_CLAIM_RATE_LIMIT,
            window_seconds=STUDY_MISSIONS_RATE_WINDOW_SECONDS)
def claim_mission():
    """Resgata a recompensa de uma missao concluida. Acesso: logado dono da missao."""
    data = _json_dict(request.get_json(silent=True))  # Beta 96: corpo nao-objeto nao e 500
    username = session.get('username') or ''
    mission_id = parse_bounded_integer(data.get('mission_id'),
                                       MISSION_ID_MIN, MISSION_ID_MAX)

    if not username or mission_id is None:
        return jsonify({"error": "Missão inválida."}), 400

    mission = next((m for m in MISSION_DEFINITIONS if m.id == mission_id), None)
    if not mission:
        return jsonify({"error": "Missão não encontrada."}), 404

    with get_db() as conn:
        # Beta 64: trava por usuário (a mesma da compra), não a global.
        # O resgate lê-e-grava o inventário (itens de missão) e a compra
        # também; no PostgreSQL a trava global não serializa contra a
        # trava por escopo da compra, e um podia sobrescrever o inventário
        # do outro (item pago sumindo). Mesmo escopo = exclusão mútua.
        # No SQLite as duas são BEGIN IMMEDIATE, sem mudança de comportamento.
        begin_scoped_transaction(conn, f"user:{username}")
        # Ciclo 7 (adversarial P3-8): claim individual alinhado ao
        # badge/claim_all — sem abrir a lista, rating_peak que o
        # badge ja conta nao pode dar 400. Conta conferida antes de
        # semear (sem missao fantasma p/ sessao de conta excluida),
        # semeia faltantes sob a trava (igual lista/claim_all) e
        # rating atual prova a conclusao rating_peak abaixo.
        u_row = conn.execute("SELECT coins, rating FROM users WHERE CAST(username AS TEXT) = ?", (username,)).fetchone()
        if not u_row:
            return jsonify({"error": "Conta não encontrada."}), 404
        _insert_missions_missing(conn, username)
        row = conn.execute(
            "SELECT progress, completed, claimed FROM missions WHERE CAST(username AS TEXT) = ? AND CAST(mission_id AS TEXT) = CAST(? AS TEXT)",
            (username, mission_id)
        ).fetchone()
        # Beta 86: conclusão efetiva — completed/claimed em texto ('abc')
        # não prendem a missão num 409 eterno: vale completed saneado OU
        # progresso cheio (a meta é mission.target); a guarda usa CAST espelhando
        # a mesma regra, então texto podre com progresso cheio resgata e
        # claimed podre não duplica (CAST('xyz') = 0 = ainda não resgatada).
        _sanitize_mission_row(conn, username, mission_id, row)
        target = mission.target
        # Ciclo 7 (P3-8): mesma regra do badge/claim_all — rating
        # atual >= meta conclui rating_peak mesmo com linha recem-
        # semeada ou progress velho (lista nunca aberta).
        _peak_done = (mission.event_key == 'rating_peak'
                      and _safe_int(u_row['rating']) >= target)
        # Beta 121: claimed negativo é "não resgatada" (a guarda SQL
        # abaixo era = 0 e claimed=-1 ficava irresgatável p/ sempre);
        # completed >= 1 conta como concluída (completed=2 recusava).
        if (not row or _safe_int(row['claimed']) >= 1  # Beta 117: claimed=2 nao prende em 409 eterno
                or (_safe_int(row['completed']) < 1 and _safe_int(row['progress']) < target
                    and not _peak_done)):
            return jsonify({"error": "Missão ainda não disponível para resgate."}), 400

        coins = _safe_int(u_row['coins'])  # Beta 72
        if _peak_done and _safe_int(row['completed']) < 1 \
                and _safe_int(row['progress']) < target:
            # Grava completed/progress junto (igual claim_all);
            # guarda claimed<=0 mantem pagamento unico.
            cursor = conn.execute(
                "UPDATE missions SET claimed = 1, completed = 1, "
                "progress = ? WHERE CAST(username AS TEXT) = ? "
                "AND CAST(mission_id AS TEXT) = CAST(? AS TEXT) "
                "AND COALESCE(CAST(claimed AS INTEGER), 0) <= 0",
                (target, username, mission_id))
        else:
            cursor = conn.execute(
                "UPDATE missions SET claimed = 1 WHERE CAST(username AS TEXT) = ? AND CAST(mission_id AS TEXT) = CAST(? AS TEXT) "
                "AND (CAST(completed AS INTEGER) >= 1 OR CAST(progress AS INTEGER) >= ?) "
                "AND COALESCE(CAST(claimed AS INTEGER), 0) <= 0",  # Beta 121: claimed=-1 resgata
                (username, mission_id, target)
            )
        # Beta 119: duplicata legada (BLOB+texto) atualiza 2 linhas; a
        # guarda claimed=0 ja garante pagamento unico — exigir ==1
        # queimava as duas sem pagar nada.
        if cursor.rowcount < 1:
            return jsonify({"error": "Esta recompensa já foi resgatada."}), 409
        # Ciclo 10 (P1 PG provado): saldo no teto int4 + recompensa
        # estourava a coluna INTEGER do PG e o resgate se perdia
        # (500); clamp iguala os dois bancos.
        conn.execute("UPDATE users SET coins = CASE WHEN COALESCE(CAST(coins AS INTEGER), 0) > 2147483647 - ? THEN 2147483647 ELSE COALESCE(CAST(coins AS INTEGER), 0) + ? END WHERE CAST(username AS TEXT) = ?", (mission.reward, mission.reward, username))  # Beta 115: coins texto nao cunha/destroi
        granted, inventory_now = _grant_mission_items(conn, username, [mission_id])
        # Beta 133 (500#331): item da missao precisa estar no inventario
        # relido; escrita concorrente absoluta que o apagou nao consome
        # claim/moedas — rollback e retry legitimo.
        _expected_item = _mission_item_info(mission_id)
        if _expected_item and _expected_item['id'] not in inventory_now:
            conn.rollback()
            return jsonify({"error": "Não foi possível resgatar agora; tente novamente."}), 409
        coins = _stored_coins(conn, username, coins + mission.reward)  # Beta 109 (300#132)

    return jsonify({"success": True, "coins": coins, "reward": mission.reward, "items": granted, "inventory": inventory_now})

@user_bp.route('/achievements', methods=['GET'])
def achievements_area():
    """Beta 294: conquistas em 3 abas. Acesso: logado (so a propria conta). -- titulos (selos), diplomas
    (30, progresso real) e vitrine (ate 3 fixados). Missoes sairam
    daqui: missao so na aba Missoes."""
    username = session.get('username') or ''
    if not username:
        return jsonify({'error': 'Nao autenticado.'}), 401
    with get_db() as conn:
        # Beta 346: MD/RF removidos nao aparecem nem contam.
        seals = [r[0] for r in conn.execute(
            "SELECT CAST(seal AS TEXT) FROM achievements "
            "WHERE CAST(username AS TEXT) = ? ORDER BY (earned_at IS NULL) DESC, earned_at ASC", (username,)).fetchall()
            if r[0] in BOT_SEALS]
        diplomas = diplomas_payload(conn, username)
        # Beta 349: progresso = MESMA contagem da concessao
        # (core/seals.py), sem teto por dia: 3 limpas no mesmo dia
        # mostram 3/3 com selo concedido; curta/adulterada/assistida
        # nao infla a tela. So reconta selo nao conquistado e para
        # ao chegar em 3 (replay e a parte cara).
        seal_progress = {seal: 0 for seal in BOT_SEALS}
        _unearned = {seal for seal in BOT_SEALS if seal not in seals}
        if _unearned:
            for seal, wins in clean_seal_wins(
                    conn, username, limit_per_seal=3).items():
                if seal in _unearned:
                    seal_progress[seal] = min(3, wins)
        showcase = [r[0] for r in conn.execute(
            "SELECT CAST(item_key AS TEXT) FROM user_showcase "
            "WHERE CAST(username AS TEXT) = ? ORDER BY position", (username,)).fetchall()
            if r[0] not in ('seal:MD', 'seal:RF')]  # Beta 346
        _inv = conn.execute(
            "SELECT inventory FROM users WHERE CAST(username AS TEXT) = ?",
            (username,)).fetchone()
        _inv_set = parse_inventory(_inv['inventory'] if _inv else '')
        showcase_limit = (SHOWCASE_LIMIT_DEFAULT
                          + ('showcase_slot_penta' in _inv_set)
                          + ('util_showcase_slot2' in _inv_set))
    return jsonify({'seals': seals, 'diplomas': diplomas, 'showcase': showcase,
                    'showcase_limit': showcase_limit,
                    'seal_progress': seal_progress, 'seal_required': 3})


@user_bp.route('/achievements/titles/seen', methods=['POST'])
@rate_limit(max_requests=MISSION_CLAIM_RATE_LIMIT,
            window_seconds=STUDY_MISSIONS_RATE_WINDOW_SECONDS)
def mark_titles_seen():
    """Beta 349: abrir a aba Titulos marca os selos da conta como
    vistos no servidor (badge vermelho apaga em qualquer aparelho).
    Idempotente e so da sessao; diploma nao e afetado."""
    username = session.get('username') or ''
    if not username:
        return jsonify({'error': 'Nao autenticado.'}), 401
    with get_db() as conn:
        conn.execute(
            "UPDATE achievements SET seen_at = CURRENT_TIMESTAMP "
            "WHERE CAST(username AS TEXT) = ? AND seen_at IS NULL "
            "AND CAST(seal AS TEXT) IN ("
            + ', '.join(f"'{seal}'" for seal in sorted(BOT_SEALS)) + ")",
            (username,))
    return jsonify({'success': True, 'seals_unseen': 0})


@user_bp.route('/achievements/diplomas/claim', methods=['POST'])
@rate_limit(max_requests=MISSION_CLAIM_RATE_LIMIT,
            window_seconds=STUDY_MISSIONS_RATE_WINDOW_SECONDS)
def claim_diploma():
    """Beta 294: resgata diploma uma vez. Acesso: logado (so a propria conta)."""
    username = session.get('username') or ''
    if not username:
        return jsonify({'error': 'Nao autenticado.'}), 401
    data = _json_dict(request.get_json(silent=True))
    key = _as_text(data.get('key')).strip()
    diploma = next((d for d in DIPLOMAS if d[0] == key), None)
    if diploma is None:
        return jsonify({'error': 'Diploma nao encontrado.'}), 404
    with get_db() as conn:
        begin_scoped_transaction(conn, f"user:{username}")
        current = next(d for d in diplomas_payload(conn, username)
                       if d['key'] == key)
        # Beta 337: motivo claro e separado — incompleto nao e o
        # mesmo erro que ja resgatado (antes os dois caiam na mesma
        # frase e o jogador nao sabia o que tinha acontecido).
        if current['claimed']:
            return jsonify({'error': 'Diploma ja resgatado.'}), 409
        if not current['completed']:
            return jsonify({'error': 'Diploma ainda nao concluido.'}), 409
        _claim_cur = conn.execute(
            "INSERT INTO diploma_claims (username, diploma_key) VALUES (?, ?) "
            "ON CONFLICT (username, diploma_key) DO NOTHING",
            (username, key))
        if getattr(_claim_cur, 'rowcount', 1) == 0:
            # Corrida: outra requisicao resgatou primeiro.
            return jsonify({'error': 'Diploma ja resgatado.'}), 409
        conn.execute(
            "UPDATE users SET coins = CASE WHEN COALESCE(CAST(coins AS INTEGER), 0) > 2147483647 - ? THEN 2147483647 ELSE COALESCE(CAST(coins AS INTEGER), 0) + ? END "
            "WHERE CAST(username AS TEXT) = ?", (diploma[4], diploma[4], username))
        penta = grant_pentacoins(conn, username, 'diploma_lendario') \
            if diploma[3] == 'lendario' else 0  # Beta 294: raro, 1x
        coins = _stored_coins(conn, username, diploma[4])
        # Ciclo 7 (P3-7): saldo pentacoin relido (autoridade do
        # servidor) junto do concedido — front nao soma na mao.
        _penta_row = conn.execute(
            "SELECT pentacoins FROM users WHERE CAST(username AS TEXT) = ?",
            (username,)).fetchone()
        pentacoins = _safe_int(_penta_row['pentacoins']) if _penta_row else 0
    return jsonify({'success': True, 'reward': diploma[4], 'coins': coins,
                    'pentacoins_granted': penta,
                    'pentacoins': pentacoins})


@user_bp.route('/achievements/showcase', methods=['POST'])
@rate_limit(max_requests=MISSION_CLAIM_RATE_LIMIT,
            window_seconds=STUDY_MISSIONS_RATE_WINDOW_SECONDS)
def save_showcase():
    """Beta 294: vitrine. Acesso: logado (so a propria conta)."""
    username = session.get('username') or ''
    if not username:
        return jsonify({'error': 'Nao autenticado.'}), 401
    data = _json_dict(request.get_json(silent=True))
    items = data.get('items')
    if not isinstance(items, list) or len(items) > SHOWCASE_LIMIT_MAX:
        return jsonify({'error': f'Escolha ate {SHOWCASE_LIMIT_DEFAULT} itens.'}), 400
    raw_count = len(items)  # Beta 295: duplicado nao fura o teto
    items = list(dict.fromkeys(_as_text(i).strip() for i in items))
    with get_db() as conn:
        begin_scoped_transaction(conn, f"user:{username}")
        _inv_row = conn.execute(
            "SELECT inventory FROM users WHERE CAST(username AS TEXT) = ?",
            (username,)).fetchone()
        _inv_set = parse_inventory(
            _inv_row['inventory'] if _inv_row else '')
        _limit = (SHOWCASE_LIMIT_DEFAULT
                  + ('showcase_slot_penta' in _inv_set)
                  + ('util_showcase_slot2' in _inv_set))
        if raw_count > _limit or len(items) > _limit:
            # Beta 337: a mensagem diz o teto real da conta (3 ou 4).
            return jsonify({'error': f'Escolha ate {_limit} itens.'}), 400
        seals = {r[0] for r in conn.execute(
            "SELECT CAST(seal AS TEXT) FROM achievements "
            "WHERE CAST(username AS TEXT) = ?", (username,)).fetchall()
            if r[0] in BOT_SEALS}  # Beta 346: MD/RF nao fixa na vitrine
        earned = {d['key'] for d in diplomas_payload(conn, username)
                  if d['completed']}
        for item in items:
            kind, _, ident = item.partition(':')
            if (kind == 'seal' and ident in seals) or \
                    (kind == 'diploma' and ident in earned):
                continue
            return jsonify({'error': 'Item nao conquistado.'}), 409
        conn.execute("DELETE FROM user_showcase WHERE CAST(username AS TEXT) = ?",
                     (username,))
        for position, item in enumerate(items):
            conn.execute(
                "INSERT INTO user_showcase (username, item_key, position) "
                "VALUES (?, ?, ?)", (username, item, position))
    return jsonify({'success': True, 'showcase': items})


@user_bp.route('/missions/daily/claim', methods=['POST'])
@rate_limit(max_requests=MISSION_CLAIM_RATE_LIMIT,
            window_seconds=STUDY_MISSIONS_RATE_WINDOW_SECONDS)
def claim_daily_mission():
    """Resgata missao do dia. Acesso: logado (so a propria conta)."""
    data = _json_dict(request.get_json(silent=True))
    username = session.get('username') or ''
    key = _as_text(data.get('key')).strip()
    if not username or not key:
        return jsonify({"error": "Missão inválida."}), 400
    definition = next((d for d in daily_definitions() if d[0] == key), None)
    if not definition:
        return jsonify({"error": "Missão do dia não encontrada."}), 404
    _key, _event, target, reward = definition
    day = server_today().isoformat()
    with get_db() as conn:
        begin_scoped_transaction(conn, f"user:{username}")
        _ensure_daily_rows(conn, username, server_today())  # linhas de hoje
        cursor = conn.execute(
            "UPDATE daily_missions SET claimed = 1 "
            "WHERE CAST(username AS TEXT) = ? AND CAST(day AS TEXT) = ? "
            "AND CAST(mission_key AS TEXT) = ? "
            "AND COALESCE(CAST(progress AS INTEGER), 0) >= ? "
            "AND COALESCE(CAST(claimed AS INTEGER), 0) <= 0",
            (username, day, key, target))
        if cursor.rowcount < 1:
            return jsonify({"error": "Esta recompensa já foi resgatada ou ainda não está pronta."}), 409
        conn.execute("UPDATE users SET coins = CASE WHEN COALESCE(CAST(coins AS INTEGER), 0) > 2147483647 - ? THEN 2147483647 ELSE COALESCE(CAST(coins AS INTEGER), 0) + ? END WHERE CAST(username AS TEXT) = ?", (reward, reward, username))
        coins = _stored_coins(conn, username, reward)
    return jsonify({"success": True, "coins": coins, "reward": reward})


@user_bp.route('/missions/claim_all', methods=['POST'])
@rate_limit(max_requests=MISSION_CLAIM_RATE_LIMIT,
            window_seconds=STUDY_MISSIONS_RATE_WINDOW_SECONDS)
def claim_all_missions():
    # Beta 136 (300#140): sem parse de 'data' morto.
    """Resgata de uma vez todas as missoes concluidas. Acesso: logado (so as proprias)."""
    username = session.get('username') or ''
    if not username:
        return jsonify({"error": "Conta inválida."}), 400

    rewards = {mission.id: mission.reward for mission in MISSION_DEFINITIONS}
    targets = {mission.id: mission.target for mission in MISSION_DEFINITIONS}  # Beta 86

    with get_db() as conn:
        # Beta 64: mesma trava por usuário do resgate individual (acima) —
        # serializa com a compra, que também lê-e-grava o inventário.
        begin_scoped_transaction(conn, f"user:{username}")
        u_row = conn.execute("SELECT coins, rating, pentacoins FROM users WHERE CAST(username AS TEXT) = ?", (username,)).fetchone()
        if not u_row:
            return jsonify({"error": "Conta não encontrada."}), 404
        _rating = _safe_int(u_row['rating'])
        _event_keys = {m.id: m.event_key for m in MISSION_DEFINITIONS}
        # Ciclo 3: semeia linhas faltantes sob a trava (igual a lista)
        # p/ rating_peak que o badge contou sem linha tambem coletar.
        _insert_missions_missing(conn, username)

        # Beta 86: busca as não resgatadas (CAST casa claimed em texto) e
        # filtra pela conclusão efetiva — completed saneado OU progresso
        # cheio — espelhando a guarda do UPDATE (mesma regra do claim).
        rows = conn.execute(
            # Beta 121: claimed=-1 entra (era = 0, irresgatável).
            # Beta 139 (500#332): sem filtro CAST de claimed — '1_0'
            # (CAST=1, _safe_int=0) nem entrava na lista; filtra e
            # saneia em Python, mesma regra do claim individual.
            "SELECT mission_id, progress, completed, claimed FROM missions WHERE CAST(username AS TEXT) = ?",
            (username,)
        ).fetchall()

        total = 0
        count = 0
        claimed_ids = []
        for row in rows:
            mission_id = _safe_int(row['mission_id'])
            if mission_id not in rewards:
                continue
            if _safe_int(row['claimed']) >= 1:
                continue
            _peak_done = (_event_keys.get(mission_id) == 'rating_peak'
                          and _rating >= targets[mission_id])
            if (_safe_int(row['completed']) < 1
                    and _safe_int(row['progress']) < targets[mission_id]
                    and not _peak_done):  # Beta 121: completed=2 conclui
                continue
            _sanitize_mission_row(conn, username, mission_id, row)
            if _peak_done and _safe_int(row['completed']) < 1 \
                    and _safe_int(row['progress']) < targets[mission_id]:
                # Rating atual prova a conclusao (mesma regra do
                # badge/lista); grava completed/progress junto.
                cursor = conn.execute(
                    "UPDATE missions SET claimed = 1, completed = 1, "
                    "progress = ? WHERE CAST(username AS TEXT) = ? "
                    "AND CAST(mission_id AS TEXT) = CAST(? AS TEXT) "
                    "AND COALESCE(CAST(claimed AS INTEGER), 0) <= 0",
                    (targets[mission_id], username, mission_id))
            else:
                cursor = conn.execute(
                    "UPDATE missions SET claimed = 1 WHERE CAST(username AS TEXT) = ? AND CAST(mission_id AS TEXT) = CAST(? AS TEXT) "
                    "AND (CAST(completed AS INTEGER) >= 1 OR CAST(progress AS INTEGER) >= ?) "
                    "AND COALESCE(CAST(claimed AS INTEGER), 0) <= 0",  # Beta 121: idem claim individual
                    (username, mission_id, targets[mission_id])
                )
            if cursor.rowcount >= 1:  # Beta 119: idem claim individual
                total += rewards[mission_id]
                count += 1
                claimed_ids.append(mission_id)
        classic_count = count

        # Ciclo 3 (conhecido): Coletar tudo coleta tambem as missoes
        # do dia de hoje e os diplomas resgataveis (antes coletava 0
        # com diaria/diploma prontos). Guardas iguais aos resgates
        # individuais; diaria antes do diploma (daily_20 pode fechar
        # com o resgate de hoje e entra na mesma coleta).
        daily_count = 0
        _ensure_daily_rows(conn, username, server_today())
        for _key, _event, _target, _reward in daily_definitions():
            _cur = conn.execute(
                "UPDATE daily_missions SET claimed = 1 "
                "WHERE CAST(username AS TEXT) = ? AND CAST(day AS TEXT) = ? "
                "AND CAST(mission_key AS TEXT) = ? "
                "AND COALESCE(CAST(progress AS INTEGER), 0) >= ? "
                "AND COALESCE(CAST(claimed AS INTEGER), 0) <= 0",
                (username, server_today().isoformat(), _key, _target))
            if _cur.rowcount >= 1:
                total += _reward
                count += 1
                daily_count += 1

        diploma_count = 0
        penta_granted = 0
        _diploma_rewards = {d[0]: d for d in DIPLOMAS}
        for _dip in diplomas_payload(conn, username):
            if not _dip['completed'] or _dip['claimed']:
                continue
            _cur = conn.execute(
                "INSERT INTO diploma_claims (username, diploma_key) "
                "VALUES (?, ?) ON CONFLICT (username, diploma_key) "
                "DO NOTHING", (username, _dip['key']))
            if getattr(_cur, 'rowcount', 1) == 0:
                continue  # corrida: outra requisicao resgatou
            total += _dip['reward']
            count += 1
            diploma_count += 1
            if _diploma_rewards[_dip['key']][3] == 'lendario':
                penta_granted += grant_pentacoins(
                    conn, username, 'diploma_lendario')

        if count == 0:
            # Beta 136 (300#140): mesmo schema do resgate com premio.
            inv_row = conn.execute("SELECT inventory FROM users WHERE CAST(username AS TEXT) = ?", (username,)).fetchone()
            return jsonify({"success": True, "coins": _safe_int(u_row['coins']), "reward": 0, "count": 0, "items": [],
                            "daily_count": 0, "diploma_count": 0,
                            "pentacoins_granted": 0,
                            "pentacoins": _safe_int(u_row['pentacoins']),
                            "inventory": sorted(parse_inventory(_as_text(inv_row['inventory']) if inv_row else ''))})

        conn.execute("UPDATE users SET coins = CASE WHEN COALESCE(CAST(coins AS INTEGER), 0) > 2147483647 - ? THEN 2147483647 ELSE COALESCE(CAST(coins AS INTEGER), 0) + ? END WHERE CAST(username AS TEXT) = ?", (total, total, username))  # Beta 115; Ciclo 10: clamp int4
        coins = _stored_coins(conn, username, _safe_int(u_row['coins']) + total)  # Beta 109 (300#132)
        granted_all, inventory_now = _grant_mission_items(conn, username, claimed_ids)
        # Beta 133 (500#331): idem claim_all — nenhum item esperado
        # pode faltar no inventario relido sem desfazer o resgate.
        _missing_items = [info['id'] for mid in claimed_ids
                          if (info := _mission_item_info(mid)) and info['id'] not in inventory_now]
        if _missing_items:
            conn.rollback()
            return jsonify({"error": "Não foi possível resgatar agora; tente novamente."}), 409
        # Ciclo 7 (adversarial P3-7): claim_all concedia pentacoin
        # (diploma lendario) mas o payload nao trazia o saldo novo
        # — tela so descobria no proximo /auth/me. Saldo relido do
        # servidor (nao soma na mao: grant e 1x por chave).
        _penta_row = conn.execute(
            "SELECT pentacoins FROM users WHERE CAST(username AS TEXT) = ?",
            (username,)).fetchone()
        pentacoins = _safe_int(_penta_row['pentacoins']) if _penta_row else 0

    return jsonify({"success": True, "coins": coins, "reward": total, "count": count, "items": granted_all, "inventory": inventory_now,
                    "classic_count": classic_count,
                    "daily_count": daily_count,
                    "diploma_count": diploma_count,
                    "pentacoins_granted": penta_granted,
                    "pentacoins": pentacoins})

@user_bp.route('/classic/ranking', methods=['GET'])
# Beta 70: o refresh do cliente é de 15 s (4/min); teto anti-martelada
# (esta rota também roda a simulação dos bots a cada chamada).
@rate_limit(max_requests=CLASSIC_RANKING_RATE_LIMIT,
            window_seconds=CLASSIC_RATE_WINDOW_SECONDS)
def classic_ranking():
    """Ranking Bermuda do modo: o jogador, os bots e outros jogadores. Acesso: logado (so o proprio
    perfil classico).
    """
    username = session.get('username') or ''
    language = request.args.get('language', 'pt')
    mode = request.args.get('mode', 'blitz')
    if mode not in CLASSIC_MODES:
        mode = 'blitz'
    if not username:
        return jsonify({"error": "Ranking inválido."}), 400

    # Ciclo 4: paginacao opt-in (bots_offset/bots_limit/
    # players_offset/players_limit). Sem parametros, payload
    # legado (todos os bots + top 100) p/ shell antigo em cache.
    # Invalido cai no padrao da pagina 1, nunca 500.
    _paged = any(k in request.args for k in (
        'bots_offset', 'bots_limit', 'players_offset', 'players_limit'))
    bots_offset = parse_bounded_integer(
        request.args.get('bots_offset'), 0,
        CLASSIC_RANKING_PAGE_OFFSET_MAX) or 0
    bots_limit = parse_bounded_integer(
        request.args.get('bots_limit'), 1,
        CLASSIC_RANKING_PAGE_LIMIT_MAX) or CLASSIC_RANKING_BOTS_PAGE_LIMIT
    players_offset = parse_bounded_integer(
        request.args.get('players_offset'), 0,
        CLASSIC_RANKING_PAGE_OFFSET_MAX) or 0
    players_limit = parse_bounded_integer(
        request.args.get('players_limit'), 1,
        CLASSIC_RANKING_PAGE_LIMIT_MAX) or CLASSIC_RANKING_PLAYERS_PAGE_LIMIT
    # Beta 44: portão de calibração removido por completo (a função sempre
    # devolvia True; a decisão do Gabriel é não bloquear nada por calibração).
    # Ciclo 4: ensure/simulacao so na pagina 1 (poll) — virar
    # pagina nao semeia perfil nem roda simulacao de novo.
    if not _paged or (bots_offset == 0 and players_offset == 0):
        ensure_classic_profile(username)
        simulate_classic_bots(username, mode)

    with get_db() as conn:
        # Beta 322 (latencia): o rating do perfil e a identidade propria
        # eram 2 SELECTs em 2 conexoes separadas a cada poll de 15 s do
        # ranking Bermuda. Agora 1 UNION ALL rotulado ('rating'/'me'),
        # com os MESMOS predicados e LIMIT 1 por ramo (o ramo devolve no
        # maximo a linha que o fetchone antigo pegava; sem linha, o ramo
        # some e valem os mesmos padroes de antes). O rating volta como
        # TEXTO p/ o _safe_int aplicar a mesma regra de sempre (NULL/
        # texto podre/real viram o padrao igual ao valor cru). As demais
        # leituras (bots e jogadores) entram na MESMA conexao: um
        # snapshot so por requisicao, nenhuma escrita nova.
        # Ciclo 4: minha posicao e o total na escada de JOGADORES
        # (universo unico abaixo: users LEFT JOIN classic_profiles,
        # rating efetivo 400 sem perfil, desempate por MIN(id);
        # fantasma sem conta fora). players_rank = 1 + quem esta a
        # frente pela MESMA expressao da lista/busca.
        # Ciclo 6: meta e pagina agrupavam TODOS os usuarios 2x por
        # poll (a pagina ainda lia identidade/avatar de todo mundo
        # p/ mostrar 20). Agora a pontual carrega n1/n2 BRUTOS (meu
        # rating efetivo MAX das gemeas e meu MIN(id), sem
        # _safe_int: gigante corrompido compara igual a antes; sem
        # perfil n1=400, sem conta n2=NULL) nos dois ramos, e
        # pagina+meta saem de UM agrupamento magro (username/uid/
        # rating) em CTE + UNION ALL, com identidade buscada so
        # p/ as linhas da pagina (MAX sobre as gemeas, o mesmo MAX
        # do agrupamento largo de antes). Payload identico, SQL=4.
        _n1 = (f"COALESCE((SELECT MAX(CAST(rating AS INTEGER)) "
               f"FROM classic_profiles "
               f"WHERE CAST(username AS TEXT) = ? "
               f"AND CAST(mode AS TEXT) = ?), {CLASSIC_SEED_RATING})")
        _n2 = ("(SELECT MIN(id) FROM users "
               "WHERE CAST(username AS TEXT) = ?)")
        _rank_rows = conn.execute(f"""
            SELECT 'rating' AS kind, CAST(rating AS TEXT) AS rating, CAST(NULL AS TEXT) AS display_name, CAST(NULL AS TEXT) AS active_banner, CAST(NULL AS TEXT) AS active_frame, {_n1} AS n1, {_n2} AS n2
            FROM (SELECT rating FROM classic_profiles WHERE CAST(username AS TEXT) = ? AND CAST(mode AS TEXT) = ? LIMIT 1) AS _classic_rating
            UNION ALL
            SELECT 'me' AS kind, CAST(NULL AS TEXT) AS rating, CAST(display_name AS TEXT) AS display_name, CAST(active_banner AS TEXT) AS active_banner, CAST(active_frame AS TEXT) AS active_frame, {_n1} AS n1, {_n2} AS n2
            FROM (SELECT display_name, active_banner, active_frame FROM users WHERE CAST(username AS TEXT) = CAST(? AS TEXT) LIMIT 1) AS _classic_me
        """, (username, mode, username, username, mode,
              username, mode, username, username)).fetchall()
        p_row = next((r for r in _rank_rows if r['kind'] == 'rating'), None)
        _me = next((r for r in _rank_rows if r['kind'] == 'me'), None)
        _n_row = p_row or _me
        _my_rating_raw = (_n_row['n1'] if _n_row
                          else CLASSIC_SEED_RATING)
        _my_uid = _n_row['n2'] if _n_row else None
        player_rating = _safe_int(p_row['rating'], CLASSIC_SEED_RATING) if p_row else CLASSIC_SEED_RATING  # Beta 72
        col_name = LANGUAGE_COLUMN_WHITELIST.get(language, "name_pt")
        if _paged:
            # Ciclo 5: pagina no banco (LIMIT/OFFSET) UNION ALL com o
            # agregado (total/a frente/sujeira/gemeas) numa consulta
            # so — poll nao materializa mais os 711 bots p/ fatiar 60.
            # Limpo (numero/rating inteiros canonicos, sem gemea; no
            # Postgres e o unico caso possivel): pagina = fatia do
            # legado pela mesma ordem, rank = 1 + rating > o meu
            # (empate fica atras, como sempre), meta vem mesmo com
            # pagina vazia. Sujo/gemea (SQLite legado): o agregado
            # denuncia e cai no caminho completo abaixo, exato.
            # Sem indice novo (planner nao usava o candidato).
            # Ciclo 8 (P0 Postgres): NULL sem tipo dentro da subquery
            # da pagina resolve p/ text no PG e o UNION com o meta
            # (COUNT/SUM bigint) recusava (500 no Bermuda inteiro);
            # CAST(NULL AS BIGINT) nos 6 NULL pagina+meta (bots e
            # jogadores abaixo). SQLite: affinity BIGINT=INTEGER,
            # resultado identico.
            _dirty = (
                "(bot_number IS NULL OR rating IS NULL "
                "OR CAST(CAST(bot_number AS INTEGER) AS TEXT) "
                "<> CAST(bot_number AS TEXT) "
                "OR CAST(CAST(rating AS INTEGER) AS TEXT) "
                "<> CAST(rating AS TEXT) "
                "OR CAST(bot_number AS INTEGER) > 1000000000000000 "
                "OR CAST(bot_number AS INTEGER) < -1000000000000000 "
                "OR CAST(rating AS INTEGER) > 1000000000000000 "
                "OR CAST(rating AS INTEGER) < -1000000000000000)")
            _page_rows = conn.execute(f"""
                SELECT kind, bot_number, bname, rating, style,
                       bots_total, ahead, dirty_total, dupes, ord_r
                FROM (
                  SELECT 'bot' AS kind, bot_number,
                         {col_name} AS bname, rating, style,
                         CAST(NULL AS BIGINT) AS bots_total,
                         CAST(NULL AS BIGINT) AS ahead,
                         CAST(NULL AS BIGINT) AS dirty_total,
                         CAST(NULL AS BIGINT) AS dupes,
                         CAST(rating AS INTEGER) AS ord_r
                  FROM classic_bots
                  WHERE CAST(username AS TEXT) = ?
                    AND CAST(mode AS TEXT) = ?
                  ORDER BY CAST(rating AS INTEGER) DESC,
                           bot_number ASC
                  LIMIT ? OFFSET ?) AS _bots_page
                UNION ALL
                SELECT 'meta', NULL, NULL, NULL, NULL, bots_total,
                       ahead, dirty_total, dupes, NULL
                FROM (
                  SELECT COUNT(*) AS bots_total,
                         COALESCE(SUM(CASE WHEN maxr > ?
                                      THEN 1 ELSE 0 END), 0) AS ahead,
                         COALESCE(SUM(dirty), 0) AS dirty_total,
                         COALESCE(SUM(cnt - 1), 0) AS dupes
                  FROM (SELECT MAX(CAST(rating AS INTEGER)) AS maxr,
                               COUNT(*) AS cnt,
                               MAX(CASE WHEN {_dirty}
                                   THEN 1 ELSE 0 END) AS dirty
                        FROM classic_bots
                        WHERE CAST(username AS TEXT) = ?
                          AND CAST(mode AS TEXT) = ?
                        GROUP BY CAST(bot_number AS INTEGER)
                       ) AS _bots_grouped) AS _bots_meta
                ORDER BY kind ASC, ord_r DESC, bot_number ASC
            """, (username, mode, bots_limit, bots_offset,
                  player_rating, username, mode)).fetchall()
            _bots_meta = next(
                (r for r in _page_rows if r['kind'] == 'meta'), None)
            if (_bots_meta is not None
                    and not _safe_int(_bots_meta['dirty_total'])
                    and not _safe_int(_bots_meta['dupes'])):
                bots = [{"rank": bots_offset + idx,
                         "number": _safe_int(r['bot_number'], 0),
                         "name": _as_text(r['bname']),
                         "rating": _safe_int(r['rating'],
                                             CLASSIC_SEED_RATING),
                         "style": _as_text(r['style']),
                         "country": classic_bot_country(
                             _safe_int(r['bot_number'], 0))}
                        for idx, r in enumerate(
                            (r for r in _page_rows
                             if r['kind'] == 'bot'), 1)]
                bots_total = _safe_int(_bots_meta['bots_total'])
                player_rank = 1 + _safe_int(_bots_meta['ahead'])
            else:
                # Fallback sujo/gemea: caminho completo de sempre,
                # dicts so da pagina (rank somado nas linhas dedup).
                bot_rows = conn.execute(
                    f"SELECT bot_number, {col_name} as bname, rating, style FROM classic_bots WHERE CAST(username AS TEXT) = ? AND CAST(mode AS TEXT) = ? ORDER BY CAST(rating AS INTEGER) DESC, bot_number ASC",  # Beta 87 (C9)
                    (username, mode)
                ).fetchall()
                _seen_bots = set()
                _dedup_rows = []
                for _r in bot_rows:
                    _num = _safe_int(_r['bot_number'], 0)
                    if _num in _seen_bots:
                        continue
                    _seen_bots.add(_num)
                    _dedup_rows.append(_r)
                bots_total = len(_dedup_rows)
                player_rank = 1 + sum(
                    _safe_int(r['rating'], CLASSIC_SEED_RATING)
                    > player_rating for r in _dedup_rows)
                bots = [{"rank": bots_offset + idx,
                         "number": _safe_int(r['bot_number'], 0),
                         "name": _as_text(r['bname']),
                         "rating": _safe_int(r['rating'],
                                             CLASSIC_SEED_RATING),
                         "style": _as_text(r['style']),
                         "country": classic_bot_country(
                             _safe_int(r['bot_number'], 0))}
                        for idx, r in enumerate(
                            _dedup_rows[bots_offset:
                                        bots_offset + bots_limit], 1)]
        else:
            # Legado sem parametros: consulta/Python de sempre,
            # intocado (escada inteira p/ shell antigo em cache).
            bot_rows = conn.execute(
                f"SELECT bot_number, {col_name} as bname, rating, style FROM classic_bots WHERE CAST(username AS TEXT) = ? AND CAST(mode AS TEXT) = ? ORDER BY CAST(rating AS INTEGER) DESC, bot_number ASC",  # Beta 87 (C9)
                (username, mode)
            ).fetchall()
            # Beta 133: gemea TEXT+BLOB do mesmo bot duplicava no ranking
            # (711 -> 712, rank do jogador deslocado). Dedup por numero
            # mantendo a primeira (maior rating, pela ordem da consulta).
            _seen_bots = set()
            _dedup_rows = []
            for _r in bot_rows:
                _num = _safe_int(_r['bot_number'], 0)
                if _num in _seen_bots:
                    continue
                _seen_bots.add(_num)
                _dedup_rows.append(_r)
            bots_all = [{"rank": idx, "number": _safe_int(r['bot_number'], 0), "name": _as_text(r['bname']), "rating": _safe_int(r['rating'], CLASSIC_SEED_RATING), "style": _as_text(r['style']), "country": classic_bot_country(_safe_int(r['bot_number'], 0))} for idx, r in enumerate(_dedup_rows, 1)]  # Beta 80; Beta 90: bot_number saneado; Beta 93: textos BLOB
            player_rank = 1 + sum(b["rating"] > player_rating for b in bots_all)
            bots_total = len(bots_all)
            bots = bots_all

        # Beta 322: jogadores na mesma conexao da leitura acima (snapshot
        # unico da requisicao; antes abria uma segunda conexao so aqui).
        # Beta 124: gemea TEXT+BLOB de perfil duplicava o jogador;
        # agrupa pelo username decodificado (maior rating das gemeas).
        # Beta 131 (500#340): perfil sem conta (fantasma) fora.
        # Beta 294: nome ATUAL + capa/moldura/pais de cada jogador,
        # MAX nas colunas de identidade (gemea = mesma conta);
        # avatar base64 fica fora, a tela usa letra + capa.
        # Ciclo 4: universo unico (users LEFT JOIN perfis, efetivo
        # 400 sem perfil, desempate MIN(id)) — lista, busca e minha
        # posicao dizem o mesmo.
        # Ciclo 6: pagina + meta num agrupamento magro so (CTE g,
        # referenciada 2x: SQLite e Postgres >=12 materializam);
        # identidade so das linhas da pagina, via o mesmo MAX sobre
        # as gemeas do username. O ramo meta (agregado sem GROUP BY
        # externo) vem sempre, mesmo com pagina vazia/alem do fim.
        # Vale paginado e legado (legado = limit 100/offset 0).
        _page_rows = conn.execute(f"""
            WITH g AS (
              SELECT CAST(u.username AS TEXT) AS username,
                     MIN(u.id) AS uid,
                     COALESCE(MAX(CAST(cp.rating AS INTEGER)),
                              {CLASSIC_SEED_RATING}) AS rating
              FROM users u LEFT JOIN classic_profiles cp
                ON CAST(cp.username AS TEXT)
                   = CAST(u.username AS TEXT)
               AND CAST(cp.mode AS TEXT) = ?
              WHERE {_PUBLIC_VISIBLE_U}
              GROUP BY CAST(u.username AS TEXT))
            SELECT kind, username, rating, display_name,
                   active_banner, active_frame,
                   active_name_effect, country_code,
                   players_rank, players_total, uid
            FROM (
              SELECT 'player' AS kind, g.username, g.rating,
                     (SELECT MAX(CAST(u2.display_name AS TEXT))
                      FROM users u2
                      WHERE CAST(u2.username AS TEXT) = g.username)
                         AS display_name,
                     (SELECT MAX(CAST(u2.active_banner AS TEXT))
                      FROM users u2
                      WHERE CAST(u2.username AS TEXT) = g.username)
                         AS active_banner,
                     (SELECT MAX(CAST(u2.active_frame AS TEXT))
                      FROM users u2
                      WHERE CAST(u2.username AS TEXT) = g.username)
                         AS active_frame,
                     (SELECT MAX(CAST(u2.active_name_effect AS TEXT))
                      FROM users u2
                      WHERE CAST(u2.username AS TEXT) = g.username)
                         AS active_name_effect,
                     (SELECT MAX(CAST(u2.country_code AS TEXT))
                      FROM users u2
                      WHERE CAST(u2.username AS TEXT) = g.username)
                         AS country_code,
                     CAST(NULL AS BIGINT) AS players_rank,
                     CAST(NULL AS BIGINT) AS players_total,
                     g.uid
              FROM g ORDER BY g.rating DESC, g.uid ASC
              LIMIT ? OFFSET ?) AS _page
            UNION ALL
            SELECT 'meta', NULL, NULL, NULL, NULL, NULL, NULL, NULL,
                   COALESCE(SUM(CASE WHEN rating > ?
                                OR (rating = ? AND uid < ?)
                                THEN 1 ELSE 0 END), 0) + 1,
                   COUNT(*), NULL
            FROM g
            ORDER BY kind ASC, rating DESC, uid ASC
        """, (mode,
              players_limit if _paged else CLASSIC_RANKING_PLAYERS_LIMIT,
              players_offset if _paged else 0,
              _my_rating_raw, _my_rating_raw, _my_uid)).fetchall()
        _meta = next((r for r in _page_rows if r['kind'] == 'meta'),
                     None)
        # Regra de sempre: sem a minha conta (_me ausente) nao ha
        # posicao; o total vem do meta mesmo assim.
        players_rank = (_safe_int(_meta['players_rank'])
                        if _meta and _me else None)
        players_total = _safe_int(_meta['players_total']) if _meta else 0
        player_rows = [r for r in _page_rows if r['kind'] == 'player']
    players = [{"rank": i, "username": _as_text(r['username']),
                "display_name": _as_text(r['display_name']) or _as_text(r['username']),
                # Beta 294: 'name' e o nome de exibicao atual.
                "name": _as_text(r['display_name']) or _as_text(r['username']),
                "active_banner": _as_text(r['active_banner']),
                "active_frame": _as_text(r['active_frame']),
                "active_name_effect": _as_text(
                    r['active_name_effect'])
                if _as_text(r['active_name_effect'])
                in NAME_EFFECT_ITEMS else "",  # Beta 358
                "country_code": _as_text(r['country_code']),
                "rating": _safe_int(r['rating'], CLASSIC_SEED_RATING)}
               for i, r in enumerate(
                   player_rows,
                   (players_offset if _paged else 0) + 1)]  # Beta 86/94; Ciclo 4: rank global da pagina
    return jsonify({"mode": mode,
                    "player": {"username": username,
                               "display_name": (_as_text(_me['display_name']) if _me else '') or username,
                               "name": (_as_text(_me['display_name']) if _me else '') or username,
                               "active_banner": _as_text(_me['active_banner']) if _me else '',
                               "active_frame": _as_text(_me['active_frame']) if _me else '',
                               "rating": player_rating, "rank": player_rank,
                               # Ciclo 4: posicao/total de jogadores
                               # (rank segue sendo o da escada de bots).
                               "players_rank": players_rank,
                               "players_total": players_total},
                    "bots": bots, "players": players,
                    # Ciclo 4: campos aditivos da paginacao (front
                    # antigo ignora; sem parametros, offsets 0).
                    "bots_total": bots_total,
                    "bots_offset": bots_offset if _paged else 0,
                    "bots_limit": bots_limit if _paged else bots_total,
                    "players_total": players_total,
                    "players_offset": players_offset if _paged else 0,
                    "players_limit": (players_limit if _paged
                                      else CLASSIC_RANKING_PLAYERS_LIMIT)})

@user_bp.route('/classic/matchmake', methods=['POST'])
@rate_limit(max_requests=CLASSIC_MATCH_RATE_LIMIT,
            window_seconds=CLASSIC_RATE_WINDOW_SECONDS)
def classic_matchmake():
    """Sorteia oponente bot Bermuda na faixa de rating pedida. Acesso: logado (so o proprio perfil
    classico).
    """
    data = _json_dict(request.get_json(silent=True))  # Beta 96: corpo nao-objeto nao e 500
    username = session.get('username') or ''
    language = request.args.get('language') or data.get('language', 'pt')
    mode = data.get('mode', 'blitz')
    # Beta 72: mode/language em tipo errado (lista/dict) estouravam
    # TypeError no `in`/`.get` de dict (500). Tipo errado é 400.
    if not isinstance(mode, str) or not isinstance(language, str):
        return jsonify({"error": "Emparelhamento inválido."}), 400
    if mode not in CLASSIC_MODES:
        mode = 'blitz'
    if not username:
        return jsonify({"error": "Emparelhamento inválido."}), 400

    # Beta 44: idem — nada de bloqueio por calibração no modo clássico.
    min_offset = parse_bounded_integer(
        data.get('min_offset', CLASSIC_MATCH_DEFAULT_MIN_OFFSET),
        -CLASSIC_MATCH_OFFSET_PARSE_LIMIT, CLASSIC_MATCH_MIN_OFFSET_CEILING)
    max_offset = parse_bounded_integer(
        data.get('max_offset', CLASSIC_MATCH_DEFAULT_MAX_OFFSET),
        CLASSIC_MATCH_MAX_OFFSET_FLOOR, CLASSIC_MATCH_OFFSET_PARSE_LIMIT)
    # Beta 141 (500#119): a faixa tem de conter o próprio rating —
    # min_offset > 0 (só bot mais forte) ou max_offset < 0 (só bot
    # mais fraco) é faixa inválida, não atalho para farmar/escolher.
    if (min_offset is None or max_offset is None or max_offset < min_offset
            or min_offset > 0 or max_offset < 0):
        return jsonify({"error": "Faixa de rating inválida."}), 400
    # -9999 ou menos = aberto para baixo; 9999 ou mais = aberto para cima.
    # Mesmo com faixa aberta, o pareamento é aleatório dentro da faixa efetiva.
    open_below = min_offset <= -CLASSIC_MATCH_OPEN_OFFSET
    open_above = max_offset >= CLASSIC_MATCH_OPEN_OFFSET
    exclude_bot_number = parse_bounded_integer(
        data.get('exclude_bot_number', 0), 0,
        CLASSIC_MATCH_OFFSET_PARSE_LIMIT) or 0

    ensure_classic_profile(username)
    simulate_classic_bots(username, mode)
    with get_db() as conn:
        p_row = conn.execute("SELECT rating FROM classic_profiles WHERE CAST(username AS TEXT) = ? AND CAST(mode AS TEXT) = ?", (username, mode)).fetchone()
        player_rating = _safe_int(p_row['rating'], CLASSIC_SEED_RATING) if p_row else CLASSIC_SEED_RATING  # Beta 72
        col_name = LANGUAGE_COLUMN_WHITELIST.get(language, "name_pt")
        # Beta 289 (500#339): piso efetivo (ver constante) vale mesmo
        # com faixa aberta para baixo.
        minimum_rating = max(0, player_rating - CLASSIC_MATCH_MAX_DROP_BELOW_PLAYER,
                             0 if open_below else player_rating + min_offset)
        maximum_rating = (
            CLASSIC_MATCH_OPEN_MAX_RATING if open_above else max(0, player_rating + max_offset)
        )

        candidates = conn.execute(f"""
            SELECT bot_number, {col_name} as bname, rating, style
            FROM classic_bots
            WHERE CAST(username AS TEXT) = ? AND CAST(mode AS TEXT) = ? AND CAST(rating AS INTEGER) BETWEEN ? AND ?
            ORDER BY bot_number
        """, (username, mode, minimum_rating, maximum_rating)).fetchall()

    if not candidates:
        # Elo fora da escala dos bots (muito baixo ou muito alto): joga contra o bot mais próximo em vez de falhar.
        with get_db() as conn:
            span = conn.execute("SELECT MIN(CAST(rating AS INTEGER)) AS low, MAX(CAST(rating AS INTEGER)) AS high FROM classic_bots WHERE CAST(username AS TEXT) = ? AND CAST(mode AS TEXT) = ?", (username, mode)).fetchone()  # Beta 92: CAST no span
            # Beta 85: rating de bot em texto fazia MAX(rating) devolver texto
            # e a comparação abaixo estourar TypeError (500 no matchmake).
            span_low = _safe_int(span['low']) if span and span['low'] is not None else None
            span_high = _safe_int(span['high']) if span and span['high'] is not None else None
            if span_low is not None and span_high is not None and (player_rating < span_low or player_rating > span_high):
                candidates = conn.execute(
                    f"""SELECT bot_number, {col_name} as bname, rating, style FROM classic_bots
                        WHERE CAST(username AS TEXT) = ? AND CAST(mode AS TEXT) = ? ORDER BY ABS(CAST(rating AS INTEGER) - ?), bot_number LIMIT 1""",  # Beta 90: CAST — rating texto não distorce a faixa
                    (username, mode, player_rating)
                ).fetchall()
    if not candidates:
        return jsonify({"error": "Nenhum adversário disponível nesta faixa."}), 404

    # Beta 133: gemea do mesmo bot nao dobra a chance no sorteio.
    _seen_candidates = set()
    _unique_candidates = []
    for _c in candidates:
        _n = _safe_int(_c['bot_number'], 0)
        if _n not in _seen_candidates:
            _seen_candidates.add(_n)
            _unique_candidates.append(_c)
    candidates = _unique_candidates
    alternatives = [c for c in candidates if _safe_int(c['bot_number']) != exclude_bot_number]  # Beta 109 (300#142): bot_number BLOB/texto nao repetia a exclusao
    bot = random.choice(alternatives or candidates)
    return jsonify({"success": True, "mode": mode, "player_rating": player_rating, "bot": {"number": _safe_int(bot['bot_number'], 0), "name": _as_text(bot['bname']), "rating": _safe_int(bot['rating'], CLASSIC_SEED_RATING), "style": _as_text(bot['style']), "country": classic_bot_country(_safe_int(bot['bot_number'], 0))}})  # Beta 86; Beta 90: bot_number saneado; Beta 93: textos BLOB

@user_bp.route('/classic/rematch', methods=['POST'])
@rate_limit(max_requests=CLASSIC_MATCH_RATE_LIMIT,
            window_seconds=CLASSIC_RATE_WINDOW_SECONDS)
def classic_rematch():
    # Beta 118: exige conta e partida Bermuda encerrada do proprio
    # jogador. Beta 124 (300#143): a decisao morava num dict de sessao
    # com teto de 20 — expulsar a partida do dict (ou trocar de sessao)
    # rerrolava ate aceitar, e status corrompido ('xyz') passava como
    # encerrada. Agora a decisao e derivada por HMAC com a SECRET_KEY
    # sobre (jogador, partida): estavel para sempre, sem estado, sem
    # rerrolagem, e imprevisivel sem a chave. Status/classic_mode fora
    # do conhecido recusam (fail-closed, espelha game.FINISHED_STATUSES).
    """Decide se o bot Bermuda aceita revanche da partida encerrada. Acesso: logado participante da
    partida Bermuda encerrada.
    """
    username = session.get('username')
    if not username:
        return jsonify({"error": "Não autenticado."}), 401
    data = _json_dict(request.get_json(silent=True))
    game_id = _text_field(data.get('game_id', '')).strip()
    if not game_id or len(game_id) > CLASSIC_REMATCH_GAME_ID_MAX_LENGTH:
        return jsonify({"error": "Partida inválida."}), 400
    with get_db() as conn:
        row = conn.execute(
            "SELECT white_user, black_user, status, classic_mode FROM games "
            "WHERE CAST(id AS TEXT) = ?", (game_id,)).fetchone()
    if not row or username not in (_as_text(row['white_user']), _as_text(row['black_user'])):
        return jsonify({"error": "Partida não encontrada."}), 404
    finished = {
        'checkmate', 'stalemate', 'insufficient_material', 'dead_position',
        'seventy_five_moves', 'fivefold_repetition', 'threefold_repetition',
        'fifty_moves', 'draw_agreed', 'draw', 'resigned', 'timeout',
        'aborted', 'finished',
    }
    if _as_text(row['status']) not in finished or _as_text(row['classic_mode']) not in CLASSIC_MODES:
        return jsonify({"error": "A revanche Bermuda vale para partida encerrada."}), 400
    digest = hmac.new(SECRET_KEY.encode('utf-8'),
                      f"classic-rematch:{username}:{game_id}".encode('utf-8'),
                      hashlib.sha256).digest()
    accepted = int.from_bytes(digest[:8], 'big') / 2**64 < CLASSIC_REMATCH_ACCEPT_PROBABILITY
    return jsonify({"accepted": accepted})


def _shop_item_category(item_id):
    # Beta 137 (500#342): categoria derivada do prefixo, nos mesmos
    # nomes das abas da loja (frames/banners/pieces).
    if item_id.startswith('frame_'):
        return 'frames'
    if item_id.startswith('banner_'):
        return 'banners'
    if item_id.startswith('skin_'):
        return 'pieces'
    if item_id.startswith('util_'):
        return 'utilities'
    return 'other'


@user_bp.route('/shop/catalog', methods=['GET'])
@rate_limit(max_requests=60, window_seconds=60)
def shop_catalog():
    # Beta 137 (500#342): metadados no catalogo (category nos itens;
    # name/rarity/mission_id nos de missao) mantendo os campos que ja
    # existiam (id/price; mission_items segue ordenado por id).
    """Catalogo da loja: itens, precos e itens de missao. Acesso: logado (guarda global)."""
    # Ciclo 5: contrato presente/loja — prices diz as moedas aceitas
    # (null = moeda nao vende o item; dual tem as duas) e name traz o
    # nome completo PT (chave i18n) do item dual, p/ confirmacao nao
    # derivar nome truncado do id nem chutar a moeda. Campos aditivos:
    # id/price/category de sempre intactos p/ shell antigo.
    def _catalog_entry(item_id, price):
        return {"id": item_id, "price": price,
                "category": _shop_item_category(item_id),
                "name": DUAL_PRICE_ITEM_NAMES.get(item_id) or UTILITY_NAMES.get(item_id),
                "prices": {"camarcoins": SHOP_ITEMS.get(item_id),
                           "pentacoins": PENTACOIN_ITEMS.get(item_id)}}
    return jsonify({
        "packs": packs_payload(),
        "penta_items": [_catalog_entry(k, v)
                        for k, v in sorted(PENTACOIN_ITEMS.items())],
        "items": [_catalog_entry(k, v)
                  for k, v in sorted(SHOP_ITEMS.items())],
        "mission_items": [
            {"id": item_id, "name": name, "rarity": rarity,
             "mission_id": mission_id,
             "category": _shop_item_category(item_id)}
            for item_id, (name, mission_id, rarity)
            in sorted(MISSION_ITEMS.items())]})


@user_bp.route('/shop/packs/<pack_id>/checkout', methods=['POST'])
@rate_limit(max_requests=SHOP_PACK_CHECKOUT_RATE_LIMIT,
            window_seconds=SHOP_PACK_CHECKOUT_RATE_WINDOW_SECONDS)
def shop_pack_checkout(pack_id):
    """Checkout de pacote com dinheiro real. Acesso: logado.
    Ciclo 2: compra DESLIGADA (Gabriel configura pagamento por
    ultimo) — sempre 503, nenhum credito de moeda."""
    if not PAYMENTS_ENABLED:
        return jsonify({"error": "Compras ainda não estão disponíveis.",
                        "code": "payments_unavailable"}), 503
    return jsonify({"error": "Compras ainda não estão disponíveis.",
                    "code": "payments_unavailable"}), 503
