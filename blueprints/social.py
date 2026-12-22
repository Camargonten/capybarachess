"""Social: ranking, amigos, presentes, mensagens, desafios diretos e
clubes (cargos, guerras, cofre, enquetes, eventos, torneios).

Permissões de clube são conferidas no servidor por cargo
(líder > vice > colíder > membro); payload de não-membro não vaza
presença/doações/feed. Escrita social usa BEGIN IMMEDIATE ou trava por
escopo — ver core/db.py.
"""
import datetime
import csv
import hashlib
import io
import json
import random
import re
import secrets
import time
import unicodedata
from flask import Blueprint, jsonify, request, session
from werkzeug.security import generate_password_hash
from core.db import begin_scoped_transaction, get_db, sql_placeholders, cleanup_ephemeral_sessions, lock_user_games_pair, IntegrityError, delete_club_completely, recalc_club_member_count, club_xp_ledger_key, club_xp_ledger_record, club_xp_ledger_seen, club_xp_ledger_day_totals, block_between, direct_challenges_opted_out_value, user_presence_invisible, presence_invisible_value, insert_game  # Beta 166 (300#41/#95): INSERT de partida unico  # Beta 137 (300#88/#93); Beta 146 (500#328): livro anti-farm; Beta 147 (500#265): bloqueio social; Beta 148 (500#244): opt-out de desafio  # Beta 116 (#78): só integridade vira 409
from blueprints.auth import is_user_admin  # Beta 146 (500#258): fila de denuncias so p/ admin
from core.audit import record_security_event  # Beta 346: exclusao de clube auditada fora do clube
from core.engine import categorize_time_control
from core.constants import BOT_SEALS, CLASSIC_MODES, CLAN_BADGES, NAME_EFFECT_ITEMS, SHOP_ITEMS, DEFAULT_TIME_CONTROL, TIME_CONTROLS, parse_time_control, canonical_time_control, is_preset_time_control  # Beta 292
from core.security import PASSWORD_HASH_METHOD, verify_password, club_join_failures, confusable_skeleton, username_fold, name_has_unsafe_chars, is_reserved_name, message_has_unsafe_chars as _message_has_unsafe_chars, rate_limit, parse_bounded_integer, google_account_is_linked, google_sub_sane  # Beta 99: hash pinado; Beta 120: esqueleto confusável; Beta 134: lockout de entrada em clube
from core.sanitize import safe_int as _safe_int, as_text as _as_text, text_field as _text_field, json_dict as _json_dict, gift_refund_amount as _gift_refund_amount, gift_paid_with_pentacoins as _gift_paid_penta  # Beta 95: helpers únicos (antes copiados em 6 módulos)
from core.identity import player_identities, display_name_of, banner_of, frame_of, name_effect_of  # Beta 294: nome/capa/moldura atuais
from core.age_gate import is_child_username as _is_child_username, public_visible_sql as _public_visible_sql  # Rodada 354/355: menor invisivel
from core.moderation import new_protocol as _mod_protocol, priority_for as _mod_priority, restriction_for as _mod_restriction, restriction_error as _mod_restriction_error  # (C) moderacao
from core.wallet import claim_quote as _claim_quote, create_quote as _create_quote, record_ledger as _record_ledger  # (C) carteira
_PUBLIC_VISIBLE_U = _public_visible_sql('u')
from core.pentacoin import DUAL_PRICE_ITEM_NAMES, PENTACOIN_ITEMS, is_reserved_sticker_text, parse_sticker_token, resolve_sticker  # Beta 294; Ciclo 2 adesivos; Ciclo 5 nome dual
from core.utilities import (  # Rodada 350 frente extra
    NON_INVENTORY_ITEMS, PROFILE_BG_CHOICES, UTILITY_NAMES,
    can_grant, charges_of, consume_charge, grant_utility,
    restore_charge, utility_active)

social_bp = Blueprint('social', __name__)


def _child_recipient_response(conn, recipient):
    """Juiz 2 (2): adulto -> crianca nao alcanca (404, igual a
    conta inexistente, sem revelar que e crianca)."""
    if recipient and _is_child_username(conn, recipient):
        return jsonify({"error": "Usuário não encontrado."}), 404
    return None


def _social_restricted(conn, username):
    return bool(_mod_restriction(conn, username, ('social',)))


def _social_restricted_response():
    return jsonify({"error": _mod_restriction_error(None),
                    "error_code": "moderation_restricted"}), 403

# Beta 134 (500#223/#224): lockout de falhas de entrada em clube.
# Teto folgado: 10 falhas em 15 min por IP+alvo travam novas
# tentativas naquele alvo ate a janela andar; acerto zera o
# contador. O alvo e o id do clube (senha) ou o SHA-256 do codigo
# de convite tentado — codigo cru nunca vira chave nem vai a log.
# Contagem em memoria, por processo (ver club_join_failures em
# core/security.py).
_CLUB_JOIN_MAX_FAILURES = 10
_CLUB_JOIN_FAILURE_WINDOW = 15 * 60
# Beta 140 (500#225, parcial): balde IP-wide do codigo de convite.
# O lockout por codigo tentado nao trava enumeracao (cada codigo
# novo nasce zerado); este balde conta TODAS as falhas de codigo do
# IP: 20 em 15 min travam novas tentativas, e acerto NAO zera.
_CLUB_CODE_IP_MAX_FAILURES = 20
# Rodada 350 (pedido do Gabriel 2026-12-22): cla UNICO. Quem ja
# esta num clube nao entra em outro nem funda outro, por nenhum
# caminho (direto, senha, codigo/link, convite, pedido aprovado).
# Legado em varios clubes mantem todos (grandfather, transicao em
# core/db.py); so entrada/fundacao nova e barrada ate sair de
# todos menos um. Fundados historicos seguem com teto proprio.
CLUB_MAX_PARTICIPATIONS = 1
CLUB_MAX_FOUNDED = 5
CLUB_SINGLE_MESSAGE = ("Você já está em um clube. Saia do clube "
                       "atual para entrar em outro.")
# Beta 140 (500#295/#296): tetos diarios de XP via cofre, por clube.
CLUB_DONATE_XP_DAILY_CAP = 500
CLUB_XP_UPGRADES_PER_DAY = 3
# Beta 160 (500#225): codigo de convite de clube expira e tem teto
# de usos. Decisao de UX (regra do Gabriel: decidir pelo mais
# logico): 30 dias acompanha o prazo ja usado p/ convite direto
# pendente, e 50 usos = tamanho padrao do clube (max_members);
# clube maior gira o codigo (1 toque da lideranca) e ganha outro
# ciclo. Codigo vazado nao vale para sempre nem enche o clube.
CLUB_INVITE_CODE_TTL_DAYS = 30
CLUB_INVITE_CODE_MAX_USES = 50

# Beta 169 (300#100, parcial): presenca e expiracoes do desafio direto
# com constantes nomeadas numa fonte so. Antes os mesmos numeros de
# regra viviam soltos em SQL/Python repetidos (janela online de 90 s em
# 8 consultas + clube, tolerancia futura de 5 s em 15 pontos, validade
# de 2 min do convite em 5 pontos): mudar a regra exigia cacar literal
# por literal e uma copia esquecida divergia em silencio. Valores e
# comportamento identicos aos literais antigos -- as consultas so
# interpolam estas constantes inteiras do modulo (nunca entrada do
# usuario), entao o SQL executado e o mesmo de antes. Restam numeros
# magicos de custos/tetos em outras areas do social (item segue aberto).
# Janela "online": o dobro do ping do cliente (45 s), senao atraso de
# rede faz o amigo piscar offline (Beta 47).
PRESENCE_ONLINE_WINDOW_SECONDS = 90
# Tolerancia p/ relogio adiantado: presenca futura alem disso nao e
# "online para sempre" nem trava a escrita do ping (Beta 99).
PRESENCE_FUTURE_TOLERANCE_SECONDS = 5
# Ping nao regrava presenca mais nova que isto (cliente pinga a cada
# 45 s; escrita condicional barata no poll, Beta 136).
PRESENCE_PING_MIN_INTERVAL_SECONDS = 30
# Beta 309: a limpeza da gemea BLOB da propria presenca no ping roda no
# maximo 1x/60 s por conta/processo (o 1o ping limpa na hora, como
# sempre; repeticao dentro da janela era so um DELETE a toa a cada
# ~45 s). A varredura global da gemea na limpeza periodica de 1 min
# (core/db.py) e a rede de seguranca p/ quem nao pinga de novo.
# Leituras de presenca toleram a gemea desde a Beta 124 (EXISTS /
# ORDER BY last_seen DESC LIMIT 1), entao a espera nao muda nada
# visivel. O dict cresce 1 entrada/conta que pinga; acima do teto ele
# zera (so antecipa limpezas, nunca pula a do 1o ping).
PRESENCE_TWIN_CLEANUP_INTERVAL_SECONDS = 60
_last_presence_twin_cleanup = {}
# Convite de desafio direto vive 2 min (envio, lista, aceite e a
# varredura de expirados leem a mesma validade).
# Beta 298: convite persistente de 30 min (era 2 min, sumia sem rastro).
DIRECT_CHALLENGE_TTL_MINUTES = 30
# Convite com created_at futuro alem disto conta como expirado, nao
# como pendente eterno (Betas 119/121). Mesmo valor da tolerancia de
# presenca hoje, mas regra propria: pode divergir sem arrastar a outra.
DIRECT_CHALLENGE_FUTURE_TOLERANCE_SECONDS = 5
# Apos recusa, o mesmo par espera este cooldown p/ redesafiar (Beta
# 121); responded_at futuro dentro da tolerancia ainda conta.
DIRECT_CHALLENGE_DECLINE_COOLDOWN_MINUTES = 10
DIRECT_CHALLENGE_DECLINE_FUTURE_TOLERANCE_MINUTES = 5
# Teto de convites pendentes por remetente p/ destinatarios distintos
# (Beta 97) e tetos das listas recebidos/enviados da caixa.
DIRECT_CHALLENGE_MAX_PENDING_PER_SENDER = 5
DIRECT_CHALLENGE_INCOMING_LIMIT = 10
DIRECT_CHALLENGE_OUTGOING_LIMIT = 20
# Enviados aparecem na caixa por este historico (depois somem da lista).
DIRECT_CHALLENGE_OUTGOING_HISTORY_DAYS = 1
# Varreduras de expirados (desafio direto e notificacoes) rodam no
# maximo 1x neste intervalo por processo; entre varreduras os SELECTs
# filtram o vencido, entao o atraso nao mostra nada expirado.
EXPIRY_SWEEP_INTERVAL_SECONDS = 60

# Beta 174 (300#100, parcial): custos/tetos da economia do clube e da
# moeda inicial travada com constantes nomeadas numa fonte so. Antes os
# mesmos numeros de regra viviam soltos e repetidos (custo do upgrade
# so no dict local, XP do check-in/meta/upgrade em dois sitios cada --
# credito e livro-razao/resposta --, teto de vagas padrao 50 em cinco
# saneamentos, meta semanal padrao 10 em tres): mudar a regra exigia
# cacar literal por literal e uma copia esquecida divergia em
# silencio (ex.: pagar 30 de XP e responder outro valor). Valores e
# comportamento identicos aos literais antigos; nenhum SQL muda (os
# numeros vao como parametros ou Python, como antes). Restam numeros
# magicos de outras areas do social (presentes/amigos/mensagens,
# clubes nao-economicos, guerras) e demais blueprints.
# Moeda inicial: ate este valor fica travado p/ transferencia nas
# primeiras 24 h da conta (anti-farm de alts, Beta 121); marca com
# relogio futuro alem da tolerancia e regravada p/ agora.
WELCOME_COINS_MAX_LOCKED = 100
WELCOME_COINS_LOCK_SECONDS = 86400
WELCOME_COINS_FUTURE_TOLERANCE_SECONDS = 300
# Doacao ao cofre: faixa do valor por doacao e conversao p/ XP do
# clube (1 XP a cada 10 moedas, com teto diario ja nomeado acima).
CLUB_DONATE_MIN_AMOUNT = 1
CLUB_DONATE_MAX_AMOUNT = 100000
CLUB_DONATE_COINS_PER_XP = 10
# Tetos de requisicao da economia do clube (doacao mais folgada que
# upgrade/check-in/meta), todos na mesma janela.
CLUB_DONATE_RATE_LIMIT = 20
CLUB_ECONOMY_WRITE_RATE_LIMIT = 10
CLUB_ECONOMY_RATE_WINDOW_SECONDS = 60
# Upgrade do cofre: preco em moedas de cada tipo e o que ele entrega
# (+10 vagas ou +100 XP, este com teto diario ja nomeado acima).
CLUB_TREASURY_SLOTS_COST = 500
CLUB_TREASURY_XP_COST = 300
CLUB_TREASURY_SLOTS_PER_UPGRADE = 10
CLUB_TREASURY_XP_PER_UPGRADE = 100
# Vagas do clube: padrao de clube novo/linha corrompida, minimo que
# ainda e teto valido, teto que o upgrade pago alcanca e teto do
# saneamento/payload (settings so mantem/reduz, nunca compra vagas).
CLUB_DEFAULT_MAX_MEMBERS = 50
CLUB_MIN_MAX_MEMBERS = 2
CLUB_MAX_MEMBERS_UPGRADE_CAP = 5000
CLUB_MAX_MEMBERS_SANE_CAP = 100000
# XP de rotina do clube: check-in diario, meta semanal resgatada,
# entrada de membro (1x por usuario/clube) e 1a criacao do dia de
# enquete/evento/torneio. Entrada e criacao valem o mesmo hoje, mas
# sao regras distintas e podem divergir sem arrastar a outra.
CLUB_CHECKIN_XP = 2
CLUB_WEEKLY_GOAL_XP = 30
CLUB_JOIN_XP = 5
CLUB_DAILY_CREATION_XP = 5
# Meta semanal de partidas: faixa que a lideranca pode gravar e
# padrao/minimo do saneamento de linha corrompida.
CLUB_WEEKLY_GOAL_MIN = 1
CLUB_WEEKLY_GOAL_MAX = 200
CLUB_WEEKLY_GOAL_DEFAULT = 10
# Nivel do clube: XP por nivel (nivel = 1 + XP // isto; o payload
# mostra o XP do proximo nivel com a mesma conta) e divisoes por
# trofeus de guerra, da maior p/ a menor.
CLUB_XP_PER_LEVEL = 100
# Beta 352 (Gabriel: XP/doacao confusos): regra unica e visivel.
# XP vem de atividade (check-in/meta/entrada/criacao) e de doacao
# (1 XP a cada 10 camarcoins, teto de 500 XP/dia por cla). O cofre
# NAO vende XP (a mesma moeda gerava XP duas vezes: ao doar e ao
# comprar) -- cofre compra vagas. Nivel da beneficio real: +2
# vagas gratis por nivel acima do 1, ate +50, somadas as compradas.
CLUB_LEVEL_BONUS_SLOTS_PER_LEVEL = 2
CLUB_LEVEL_BONUS_SLOTS_CAP = 50
CLUB_DIVISION_THRESHOLDS = ((20, 'Mestre'), (10, 'Diamante'),
                            (5, 'Ouro'), (3, 'Prata'), (1, 'Bronze'))

# Beta 175 (300#100, parcial): presentes, amigos e mensagens diretas
# com constantes nomeadas numa fonte so. Antes os mesmos numeros de
# regra viviam soltos e repetidos (validade do presente de 7 dias em
# 4 consultas + expiracao, validade do pedido de amizade de 30 dias
# em 5 pontos, teto da caixa de 50 em lista e notificacao, mensagem
# de 500 caracteres no envio/edicao/snapshot da denuncia): mudar a
# regra exigia cacar literal por literal e uma copia esquecida
# divergia em silencio (ex.: caixa menor que o teto de pendentes
# escondia presente legitimo). Valores e comportamento identicos aos
# literais antigos -- as consultas so interpolam estas constantes
# inteiras do modulo (nunca entrada do usuario), entao o SQL
# executado e o mesmo de antes. Textos de erro com o numero escrito
# ("maximo 200 caracteres") seguem literais, como os demais textos
# traduzidos. Restam numeros magicos de outras areas do social
# (clubes nao-economicos, guerras, bloqueio/silencio) e blueprints.
# Janela comum dos rate limits deste dominio e teto das leituras
# (caixa de avisos, lista de amigos, partidas ao vivo).
SOCIAL_RATE_WINDOW_SECONDS = 60
SOCIAL_READ_RATE_LIMIT = 60
ONLINE_RANKING_LIMIT = 100  # Ciclo 4: top do ranking online (era o literal LIMIT 100)
RANKING_SEARCH_LIMIT = 20  # Ciclo 4: teto da busca de ranking
BERMUDA_SEED_RATING = 400  # Ciclo 4: rating efetivo sem perfil Bermuda (mesmo seed da lista)
# Presentes: envio mais restrito que responder/cancelar; taxa fixa
# somada ao preco do item; recado curto opcional.
GIFT_SEND_RATE_LIMIT = 8
GIFT_ACTION_RATE_LIMIT = 15
GIFT_MESSAGE_MAX_CHARS = 200
GIFT_FEE_COINS = 50
# Presente pendente vive 7 dias (varredura, caixa, tetos e resposta
# leem a mesma validade); created_at futuro alem da tolerancia
# expira, nao fica pendente eterno (Beta 115).
GIFT_TTL_DAYS = 7
GIFT_FUTURE_TOLERANCE_DAYS = 1
# Tetos de pendentes: por remetente e por destinatario (este no
# tamanho da caixa, senao presente novo some alem do limite dela).
GIFT_MAX_PENDING_PER_SENDER = 20
GIFT_MAX_PENDING_PER_RECIPIENT = 50
GIFT_INBOX_LIMIT = 50
# Ciclo 4: teto da caixa de presentes da Administracao na mesma
# caixa de avisos (era o literal LIMIT 20 da SELECT separada).
# Beta 342: 100, nao 20 -- 20 escondia presente antigo ate resgatar
# os novos (expirava igual); 100 alinha com a caixa paginada.
ADMIN_GIFT_INBOX_LIMIT = 100
# Tentativas da escrita guardada do inventario no aceite (Beta 81)
# antes do ultimo recurso sem guarda.
GIFT_INVENTORY_WRITE_ATTEMPTS = 10
# Amizade: pedir mais restrito que responder/remover.
FRIEND_REQUEST_SEND_RATE_LIMIT = 10
FRIEND_ACTION_RATE_LIMIT = 15
# Pedido pendente vive 30 dias (envio, reciproco, resposta, lista e
# caixa leem a mesma validade), com a mesma tolerancia futura do
# presente hoje -- regra propria, pode divergir sem arrastar a outra.
FRIEND_REQUEST_TTL_DAYS = 30
FRIEND_REQUEST_FUTURE_TOLERANCE_DAYS = 1
# Apos recusa, o mesmo par espera este cooldown p/ pedir de novo.
FRIEND_DECLINE_COOLDOWN_HOURS = 24
# Tetos de pendentes enviados/recebidos (recebido no tamanho da
# caixa) e teto da caixa de pedidos recebidos.
FRIEND_MAX_PENDING_SENT = 20
FRIEND_MAX_PENDING_RECEIVED = 50
FRIEND_INBOX_LIMIT = 50
# Lista de amigos confirmados e rating de linha corrompida.
FRIENDS_LIST_LIMIT = 500
FRIEND_RATING_FALLBACK = 400
# Partidas ao vivo p/ espectar: teto da descoberta, tolerancia p/
# updated_at futuro e relogio de linha corrompida.
ACTIVE_GAMES_DISCOVERY_LIMIT = 20
ACTIVE_GAMES_FUTURE_TOLERANCE_DAYS = 1
ACTIVE_GAMES_TIME_INITIAL_FALLBACK = 180
ACTIVE_GAMES_TIME_INCREMENT_FALLBACK = 2
# Mensagem direta: rota de leitura+envio, tamanho maximo (envio,
# edicao e snapshot da denuncia) e pagina da conversa.
DIRECT_MESSAGE_RATE_LIMIT = 90
DIRECT_MESSAGE_MAX_CHARS = 500
DIRECT_MESSAGE_PAGE_LIMIT = 50
# Ciclo 15: assinatura opt-in do poll da DM (hex do sha256 do
# payload inteiro; curta p/ a resposta cheia nao inchar).
DIRECT_MESSAGE_SIG_HEX_CHARS = 16
# Apagar/editar a propria mensagem e denunciar a recebida; motivo
# da denuncia e curto, como o recado do presente.
DIRECT_MESSAGE_ACTION_RATE_LIMIT = 30
DIRECT_MESSAGE_REPORT_RATE_LIMIT = 10
DIRECT_MESSAGE_REPORT_REASON_MAX_CHARS = 200
# Fila de denuncias do admin: teto por leitura e de requisicoes.
MESSAGE_REPORTS_QUEUE_LIMIT = 100
MESSAGE_REPORTS_QUEUE_RATE_LIMIT = 30

# Beta 176 (300#100, parcial): bloqueio, silencio e preferencias de
# privacidade (opt-out de desafio direto e presenca invisivel) com
# constantes nomeadas numa fonte so. Antes os tetos de bloqueio/mute
# viviam soltos no meio do arquivo, longe das demais constantes, e
# os rate limits das 10 rotas eram literais repetidos (20/60 em
# 60 s): mudar a regra exigia cacar literal por literal e uma copia
# esquecida divergia em silencio. Valores e comportamento identicos
# aos literais antigos; a janela reusa SOCIAL_RATE_WINDOW_SECONDS
# (Beta 175), como as demais rotas sociais. Restam numeros magicos
# de clubes nao-economicos, guerras e demais blueprints.
# Tetos por conta: bloquear/silenciar alem disto e recusado (quem ja
# passa do teto mantem a lista; so entrada nova e barrada) e as
# listas devolvem no maximo o teto, na mesma fonte.
USER_BLOCKS_MAX = 500
USER_MUTES_MAX = 500
# Bloquear/desbloquear e silenciar/dessilenciar: acoes de escrita
# com o mesmo teto hoje, mas regras distintas (podem divergir).
USER_BLOCK_ACTION_RATE_LIMIT = 20
USER_MUTE_ACTION_RATE_LIMIT = 20
# Listas de bloqueados/silenciados (leitura da propria lista).
PRIVACY_LIST_RATE_LIMIT = 60
# Preferencias de privacidade: ler mais folgado que gravar (gravar
# opt-out/invisivel expira convites pendentes na mesma transacao).
PRIVACY_PREFERENCE_READ_RATE_LIMIT = 60
PRIVACY_PREFERENCE_WRITE_RATE_LIMIT = 20

# Beta 177 (300#100, parcial): guerras de clube com constantes
# nomeadas numa fonte so. Antes os numeros de regra viviam soltos e
# repetidos (duracao padrao 24 h em declarar/aceitar/payload, teto
# de 168 h em declarar/aceitar, empate valendo 0,5 em pontuacao,
# payload e agregado do clube, XP 50/30/20 so no encerramento,
# rate limits das 5 rotas como literais) e o teto de partidas/
# meios-lances vivia no meio do arquivo, longe das demais
# constantes: mudar a regra exigia cacar literal por literal e uma
# copia esquecida divergia em silencio (ex.: aceitar guerra mais
# longa que o declarar permite). Valores e comportamento identicos
# aos literais antigos -- as consultas so interpolam estas
# constantes numericas do modulo (nunca entrada do usuario), entao
# o SQL executado e o mesmo de antes; a janela reusa
# SOCIAL_RATE_WINDOW_SECONDS (Beta 175). Restam numeros magicos de
# clubes nao-economicos (criar/entrar/detalhe/cargos/enquetes/
# eventos/torneios/convites) e demais blueprints.
# Declarar/render sao as acoes mais raras; responder/cancelar a
# pendente ficam no meio; o chat da guerra e o mais folgado.
CLUB_WAR_DECLARE_RATE_LIMIT = 5
CLUB_WAR_SURRENDER_RATE_LIMIT = 5
CLUB_WAR_RESPOND_RATE_LIMIT = 10
CLUB_WAR_CANCEL_RATE_LIMIT = 10
CLUB_WAR_MESSAGE_RATE_LIMIT = 30
# Duracao da guerra: padrao de quem nao informa (e de linha
# corrompida no aceite/payload) e teto que o declarar aceita e o
# aceite saneia -- as duas pontas leem a mesma faixa.
CLUB_WAR_DURATION_DEFAULT_HOURS = 24
CLUB_WAR_DURATION_MAX_HOURS = 168
# Guerra pendente sem resposta expira neste prazo; created_at
# futuro alem da tolerancia de relogio tambem expira (Beta 108),
# nao fica pendente eterna bloqueando os dois clubes.
CLUB_WAR_PENDING_TTL_HOURS = 48
CLUB_WAR_PENDING_FUTURE_TOLERANCE_MINUTES = 5
# Cooldown entre o mesmo par apos encerrar/recusar/expirar (anti
# farm de trofeu/XP redeclarando na hora); finished_at futuro
# dentro da tolerancia ainda conta, alem dela nao bloqueia p/
# sempre (Beta 116). Tolerancia propria, distinta da pendente.
CLUB_WAR_PAIR_COOLDOWN_HOURS = 1
CLUB_WAR_COOLDOWN_FUTURE_TOLERANCE_MINUTES = 5
# Recompensa: so guerra com este minimo de partidas pontuadas
# paga trofeu/XP (rendicao instantanea cancela sem pagar), e
# trofeu/XP so 1x por clube nesta janela (rotacionar adversario
# nao farma), com a mesma tolerancia p/ finished_at futuro.
CLUB_WAR_MIN_SCORED_GAMES = 2
CLUB_WAR_REWARD_WINDOW_DAYS = 1
CLUB_WAR_REWARD_FUTURE_TOLERANCE_MINUTES = 5
# XP do encerramento recompensado: vencedor, empate (os dois) e
# perdedor que pontuou; perdedor zerado nao ganha (Beta 143).
CLUB_WAR_WINNER_XP = 50
CLUB_WAR_DRAW_XP = 30
CLUB_WAR_LOSER_XP = 20
# Pontos por partida: vitoria e empate, na pontuacao da guerra,
# no payload (MVP) e no agregado de pontos do clube -- uma fonte
# so p/ as tres contas nunca divergirem.
CLUB_WAR_WIN_POINTS = 1.0
CLUB_WAR_DRAW_POINTS = 0.5
# Beta 143 (500#315/#316): teto de partidas pontuadas por jogador
# e meios-lances minimos para pontuar na guerra. Rendicao/
# abandono combinado exige o dobro: 10 meios-lances e render era
# o farm mais barato de ponto de guerra; mate/empate pelo
# tabuleiro segue em 10.
CLUB_WAR_PLAYER_GAME_CAP = 10
CLUB_WAR_MIN_PLIES = 10
CLUB_WAR_RESIGN_MIN_PLIES = 20
# Payload da guerra: tabela de jogadores (MVP primeiro), chat
# recente e historico de guerras do clube no detalhe.
CLUB_WAR_MEMBER_STATS_LIMIT = 10
CLUB_WAR_MESSAGES_LIMIT = 30
CLUB_WAR_HISTORY_LIMIT = 12
CLUB_WAR_HISTORY_PAYLOAD_LIMIT = 8
# Chat da guerra: mensagem curta, como o recado do presente.
CLUB_WAR_MESSAGE_MAX_CHARS = 400

# Beta 178 (300#100, parcial): clubes nao-economicos (lista/criar/
# entrar/detalhe/pedidos/sair, ranking, settings, cargos/membros,
# codigo de convite e convites diretos) com constantes nomeadas numa
# fonte so. Antes os numeros de regra viviam soltos e repetidos
# (senha 4-128 em criar/settings/entrar, rating de reserva 400 em
# lista/entrar/detalhe/pedido/convite, convite e pedido de entrada
# de 30 dias em varredura/lista/resposta, pontos do ranking em lista
# e ranking, rate limits das 19 rotas como literais): mudar a regra
# exigia cacar literal por literal e uma copia esquecida divergia em
# silencio (ex.: aceitar convite mais velho que a lista mostra).
# Valores e comportamento identicos aos literais antigos -- as
# consultas so interpolam estas constantes inteiras do modulo
# (nunca entrada do usuario), entao o SQL executado e o mesmo de
# antes; a janela reusa SOCIAL_RATE_WINDOW_SECONDS (Beta 175).
# Textos de erro com o numero escrito ("entre 3 e 30 caracteres")
# seguem literais, como os demais textos traduzidos. O chat/desafio
# interno/pin/like/follow/enquetes/eventos/torneios/export ganharam
# as constantes proprias logo abaixo (Beta 179); restam numeros
# magicos dos demais blueprints (payload extra: Beta 180).
# Leitura da lista/detalhe e a mais folgada; criar/transferir sao
# raros; entrar/sair ficam no meio; gestao (settings/cargos/kick/
# unban/mute/perfil/pedidos/convites) num teto so; ranking e a
# caixa de convites recebidos leem no mesmo ritmo.
CLUB_READ_RATE_LIMIT = 120
CLUB_CREATE_RATE_LIMIT = 5
CLUB_JOIN_RATE_LIMIT = 15
CLUB_LEAVE_RATE_LIMIT = 15
CLUB_MANAGE_RATE_LIMIT = 20
CLUB_TRANSFER_RATE_LIMIT = 5
CLUB_DELETE_RATE_LIMIT = 5  # Beta 346: excluir clube e raro/destrutivo
CLUB_RANKING_RATE_LIMIT = 60
CLUB_INVITE_CODE_ROTATE_RATE_LIMIT = 10
CLUB_MY_INVITES_RATE_LIMIT = 60
# Lista e ranking de clubes: teto de linhas devolvidas em cada um.
CLUB_LIST_LIMIT = 50
CLUB_RANKING_LIMIT = 50
# Rating de linha corrompida/ausente nas contas de entrada e no
# recomendado/detalhe (rating inicial do jogo).
CLUB_RATING_FALLBACK = 400
# Pontos exibidos na lista/ranking: por trofeu e XP por ponto
# (mais o numero de membros, 1 ponto cada) -- uma fonte so p/ as
# duas telas nunca divergirem.
CLUB_RANKING_POINTS_PER_TROPHY = 10
CLUB_RANKING_XP_PER_POINT = 10
# Brasao do clube: padrao de linha corrompida/ausente e faixa que
# criar/settings aceitam.
CLUB_BADGE_ID_DEFAULT = 1
CLUB_BADGE_ID_MIN = 1
CLUB_BADGE_ID_MAX = 10
# Rating minimo de entrada: teto que criar/settings aceitam.
CLUB_ENTRY_MIN_RATING_MAX = 3000
# Nome do clube: faixa de caracteres da fundacao.
CLUB_NAME_MIN_CHARS = 3
CLUB_NAME_MAX_CHARS = 30
# Descricao do clube: teto na fundacao e nas settings (mesma regra).
CLUB_DESCRIPTION_MAX_CHARS = 200
# Senha do clube privado: faixa aceita ao criar/trocar e teto
# conferido antes do scrypt na entrada.
# Beta 289 (500#224): senha NOVA (criar/trocar) exige 8+; o minimo
# antigo de 4 segue como piso historico — clube ja criado com senha
# curta continua entrando com ela (join nao confere minimo, so o
# hash + lockout por IP+clube), sem invalidar ninguem de surpresa.
# Quem trocar a senha ja cai na regra nova.
CLUB_PASSWORD_MIN_CHARS = 4
CLUB_PASSWORD_NEW_MIN_CHARS = 8
CLUB_PASSWORD_MAX_CHARS = 128
# Custo de fundar um clube, em Camarcoins (conferencia, debito
# guardado e saldo devolvido leem o mesmo valor).
CLUB_CREATE_COST_COINS = 600
# Pedido de entrada: validade do pendente, tolerancia p/ data
# futura na lista da lideranca, teto da lista e cooldown apos
# recusa antes de pedir de novo.
CLUB_JOIN_REQUEST_TTL_DAYS = 30
CLUB_JOIN_REQUEST_FUTURE_TOLERANCE_DAYS = 1
CLUB_JOIN_REQUESTS_PAYLOAD_LIMIT = 100
CLUB_JOIN_DECLINE_COOLDOWN_HOURS = 24
# Detalhe do clube: pagina de membros (padrao e teto), teto do
# deslocamento, pagina do chat (padrao e teto) e desafios abertos
# listados.
CLUB_DETAIL_MEMBERS_LIMIT = 500
CLUB_DETAIL_MEMBERS_OFFSET_MAX = 10000
CLUB_DETAIL_MESSAGES_DEFAULT_LIMIT = 40
CLUB_DETAIL_MESSAGES_MAX_LIMIT = 100
CLUB_DETAIL_CHALLENGES_LIMIT = 10
# Textos das settings do clube: teto de cada campo (descricao ja
# nomeada acima, vale p/ fundacao e settings).
CLUB_ANNOUNCEMENT_MAX_CHARS = 300
CLUB_WELCOME_MESSAGE_MAX_CHARS = 300
CLUB_RULES_MAX_CHARS = 500
CLUB_SLOGAN_MAX_CHARS = 80
CLUB_TAG_MAX_CHARS = 8
CLUB_OFFICER_NOTES_MAX_CHARS = 500
CLUB_WATCHLIST_MAX_CHARS = 300
# Transferir a lideranca exige autenticacao fresca neste prazo.
CLUB_TRANSFER_FRESH_AUTH_SECONDS = 600
# Silencio no chat do clube: duracao padrao e teto (0 remove).
CLUB_MUTE_DEFAULT_HOURS = 24
CLUB_MUTE_MAX_HOURS = 720
# Apelido/titulo do membro no clube: mesmo teto nos dois campos.
CLUB_MEMBER_PROFILE_TEXT_MAX_CHARS = 24
# Snapshot de auditoria da expulsao: apelido cortado neste teto.
CLUB_KICK_SNAPSHOT_NICKNAME_MAX_CHARS = 40
# Convite direto da lideranca: validade do pendente (varredura,
# caixa e resposta leem a mesma) e tolerancia p/ data futura.
CLUB_INVITE_TTL_DAYS = 30
CLUB_INVITE_FUTURE_TOLERANCE_DAYS = 1
# Codigo de convite gerado: tamanho normal, tentativas de nao
# colidir e tamanho maior do ultimo recurso.
CLUB_INVITE_CODE_BYTES = 5
CLUB_INVITE_CODE_ATTEMPTS = 20
CLUB_INVITE_CODE_FALLBACK_BYTES = 6
# Feed/auditoria do clube: teto do detalhe gravado e retencao
# (exceto 'join', livro-razao do XP de entrada).
CLUB_EVENT_DETAIL_MAX_CHARS = 200
CLUB_EVENT_RETENTION_DAYS = 180

# Beta 179 (300#100): chat do clube (mensagem/pin/like/apagar),
# follow, desafio interno, enquetes, eventos, torneios e export
# com constantes nomeadas numa fonte so, no mesmo padrao da Beta
# 178. Antes os numeros de regra viviam soltos (rate limits das 15
# rotas, teto da mensagem, validade do desafio repetida na criacao
# e no aceite, faixa de opcoes da enquete separada do indice maximo
# do voto, duracao do torneio, tetos do CSV): mudar a regra exigia
# cacar literal por literal. Valores e comportamento identicos --
# as consultas so interpolam estas constantes inteiras do modulo
# (nunca entrada do usuario), entao o SQL executado e o mesmo; a
# janela reusa SOCIAL_RATE_WINDOW_SECONDS e o rating de reserva do
# export reusa CLUB_RATING_FALLBACK. Os tetos ja nomeados na Beta
# 71 (enquetes abertas/idade, eventos futuros/horizonte/RSVP,
# torneios ativos) seguem onde estavam. Restam numeros magicos
# dos demais blueprints (payload extra: Beta 180).
# Rate limits: ler/curtir e folgado; criar torneio e raro; criar/
# encerrar enquete e evento, exportar ficam no meio; postar/votar/
# confirmar presenca/seguir/apagar no mesmo ritmo; desafio interno
# (criar/aceitar/cancelar) num teto so.
CLUB_CHAT_MESSAGE_RATE_LIMIT = 30
CLUB_CHAT_PIN_RATE_LIMIT = 20
CLUB_CHAT_LIKE_RATE_LIMIT = 60
CLUB_CHAT_DELETE_RATE_LIMIT = 30
CLUB_FOLLOW_RATE_LIMIT = 30
CLUB_CHALLENGE_RATE_LIMIT = 15
CLUB_POLL_MANAGE_RATE_LIMIT = 10
CLUB_POLL_VOTE_RATE_LIMIT = 30
CLUB_EVENT_CREATE_RATE_LIMIT = 10
CLUB_EVENT_RSVP_RATE_LIMIT = 30
CLUB_TOURNAMENT_CREATE_RATE_LIMIT = 5
CLUB_EXPORT_RATE_LIMIT = 10
# Mensagem do chat do clube: teto de caracteres aceito.
CLUB_MESSAGE_MAX_CHARS = 400
# Auditoria da mensagem apagada: trecho do hash do conteudo.
CLUB_MESSAGE_DELETE_AUDIT_HASH_CHARS = 16
# Desafio interno aberto: validade e tolerancia p/ data futura
# (criacao e aceite varrem com a mesma regra).
CLUB_CHALLENGE_TTL_DAYS = 1
CLUB_CHALLENGE_FUTURE_TOLERANCE_DAYS = 1
# Partida do desafio aceito: tamanho do id gerado e limiar do
# sorteio de cor (abaixo dele o criador joga de brancas).
CLUB_CHALLENGE_GAME_ID_BYTES = 8
CLUB_CHALLENGE_WHITE_DRAW_THRESHOLD = 0.5
# Beta 289 (500#275): desafio interno de clube e adversario escolhido
# a dedo -- sem teto, duas contas combinadas jogavam ranqueado o dia
# inteiro uma contra a outra (o antifarm de par encolhe rating/moedas,
# mas as 3 primeiras do dia valiam integral e o ciclo reabria todo
# dia). Decisao (delegada por Gabriel, melhor UX): o desafio continua
# existindo e valendo rating nas 3 primeiras partidas do par no dia
# (mesma janela integral do antifarm de par); da 4a em diante no mesmo
# dia a partida acontece igual, mas amistosa (rated=0). Ritmo
# personalizado tambem nao vale rating no clube (mesma regra da fila,
# 500#120): ranqueado so em ritmo pronto. Bermuda (classic) segue
# valendo no rating Bermuda, como antes.
CLUB_CHALLENGE_RATED_PAIR_DAILY_MAX = 3  # ranqueadas do par/dia no clube
# Enquete: teto da pergunta, faixa de opcoes, teto de cada opcao
# e indice maximo do voto (opcoes maximas menos um).
CLUB_POLL_QUESTION_MAX_CHARS = 160
CLUB_POLL_OPTIONS_MIN = 2
CLUB_POLL_OPTIONS_MAX = 10
CLUB_POLL_OPTION_MAX_CHARS = 60
CLUB_POLL_OPTION_INDEX_MAX = 9
# Evento do clube: teto do titulo.
CLUB_CALENDAR_EVENT_TITLE_MAX_CHARS = 120
# Torneio interno: teto do nome e duracao padrao/faixa em dias.
CLUB_TOURNAMENT_NAME_MAX_CHARS = 80
CLUB_TOURNAMENT_DAYS_DEFAULT = 7
CLUB_TOURNAMENT_DAYS_MIN = 1
CLUB_TOURNAMENT_DAYS_MAX = 30
# Export CSV de membros: teto da consulta e teto final de linhas
# apos deduplicar gemeas TEXT/BLOB.
CLUB_EXPORT_ROWS_SQL_LIMIT = 10000
CLUB_EXPORT_ROWS_MAX = 5000

# Beta 180 (300#100, parcial): payload extra do clube
# (_club_extra_payload) com constantes nomeadas numa fonte so, no
# mesmo padrao das Betas 178/179. Antes os numeros de regra viviam
# soltos na montagem do detalhe (meta de check-ins/mensagens
# repetida no progresso e na meta, limiares das conquistas, tetos
# das listas do payload, pontos do torneio interno, tolerancia
# futura das partidas ao vivo/recentes e rating de reserva ainda
# literal): mudar a regra exigia cacar literal por literal e uma
# copia esquecida divergia em silencio (ex.: progresso cortado
# numa meta e exibido com outra). Valores e comportamento
# identicos -- as consultas so interpolam estas constantes
# numericas do modulo (nunca entrada do usuario), entao o SQL
# executado e o mesmo; o rating de reserva reusa
# CLUB_RATING_FALLBACK (Beta 178). Formatos de texto/data
# (substr de 10/7 caracteres, arredondar contribuicao em 1 casa)
# e 0/1 de presenca seguem literais: nao sao regra do payload.
# Restam numeros magicos dos demais blueprints.
# Contribuicao do membro: pontos de guerra + check-ins + doado
# convertido nesta taxa (moedas doadas por ponto).
CLUB_CONTRIBUTION_DONATED_COINS_PER_POINT = 100
# Atividade do clube: hoje e os dias anteriores da janela (a tela
# mostra 7 dias: hoje mais este retrocesso).
CLUB_ACTIVITY_LOOKBACK_DAYS = 6
# Missoes semanais do payload: meta de check-ins e de mensagens
# (a de partidas e a meta semanal configurada do clube).
CLUB_MISSION_CHECKINS_GOAL = 5
CLUB_MISSION_MESSAGES_GOAL = 20
# Conquistas do clube: limiar de cada selo (o numero no nome e o
# da chave que a tela ja conhece; o valor mora so aqui).
CLUB_ACHIEVEMENT_MEMBERS_5 = 5
CLUB_ACHIEVEMENT_MEMBERS_10 = 10
CLUB_ACHIEVEMENT_MEMBERS_25 = 25
CLUB_ACHIEVEMENT_XP_100 = 100
CLUB_ACHIEVEMENT_XP_500 = 500
CLUB_ACHIEVEMENT_TROPHY_1 = 1
CLUB_ACHIEVEMENT_TROPHY_5 = 5
CLUB_ACHIEVEMENT_CHAT_50 = 50
CLUB_ACHIEVEMENT_ACTIVE_10 = 10
# Listas do payload: enquetes encerradas recentes (as abertas
# entram todas), eventos buscados com folga e exibidos, torneios
# recentes e tabela de cada um, feed de auditoria, partidas ao
# vivo/recentes, rankings internos e banidos (so oficial ve).
CLUB_CLOSED_POLLS_PAYLOAD_LIMIT = 3
CLUB_EVENTS_PAYLOAD_FETCH_LIMIT = 50
CLUB_EVENTS_PAYLOAD_LIMIT = 5
CLUB_TOURNAMENTS_PAYLOAD_LIMIT = 3
CLUB_TOURNAMENT_STANDINGS_LIMIT = 10
CLUB_FEED_PAYLOAD_LIMIT = 20
CLUB_FEED_SLIM_PAYLOAD_LIMIT = 10  # Ciclo 4: slim le so o que manda (era ler 20 p/ mandar 10)
# Ciclo 4: acima disto, atividade/live/recent trocam a lista de
# binds (2N) por IN (SELECT ... club_members) — provado mais
# barato e identico (inclusive gemea) no clube grande; abaixo, a
# lista de sempre byte a byte. member_stats/torneio mantem a
# lista (subquery foi mais lenta ali; teto de binds registrado).
CLUB_MEMBER_IN_SUBQUERY_THRESHOLD = 500
CLUB_LIVE_GAMES_PAYLOAD_LIMIT = 10
CLUB_RECENT_GAMES_PAYLOAD_LIMIT = 10
CLUB_INTERNAL_RANKING_LIMIT = 10
CLUB_TOP_CONTRIBUTORS_LIMIT = 5
CLUB_STUDY_RANKING_LIMIT = 5
CLUB_HALL_OF_FAME_LIMIT = 5
CLUB_BANS_PAYLOAD_LIMIT = 200
# Pontos da tabela do torneio interno: vitoria e empate (regra
# propria, distinta dos pontos de guerra ja nomeados na Beta 177).
CLUB_TOURNAMENT_WIN_POINTS = 1.0
CLUB_TOURNAMENT_DRAW_POINTS = 0.5
# Partida ao vivo/recente com updated_at futuro alem disto nao
# entra no payload (relogio adiantado nao fixa partida no topo).
CLUB_PAYLOAD_GAMES_FUTURE_TOLERANCE_DAYS = 1

# Beta 154 (300#101): listas explicitas unicas das linhas de clube,
# no mesmo padrao de _GAME_ROW_COLUMNS (Beta 153). Antes eram 19
# SELECT * (clubes/guerras/enquetes/eventos/torneios/convites): toda
# coluna nova no schema entrava na linha lida sem ninguem decidir.
# Cada lista e exatamente o schema real da tabela (base + migracoes
# de core/db.py), conferida por teste contra PRAGMA table_info; os
# payloads seguem montados campo a campo (password_hash nunca sai,
# officer_notes/watchlist so para oficial, como ja era).
_CLUB_ROW_COLUMNS = (
    'id, name, description, leader, badge_id, privacy, password_hash, '
    'min_rating, member_count, created_at, announcement, '
    'pinned_message_id, xp, trophies, invite_code, max_members, '
    'invite_code_created_at, invite_code_uses, '  # Beta 160 (500#225)
    'recruiting_open, welcome_message, rules, slogan, tag, accent, '
    'treasury, weekly_goal, goal_claimed_week, founder, '
    'featured_member, officer_notes, watchlist, '
    'name_skeleton, tag_skeleton')  # Ciclo 11: esqueleto gravado
_CLUB_WAR_ROW_COLUMNS = (
    'id, club_a, club_b, status, friendly, duration_hours, starts_at, '
    'ends_at, winner_club_id, score_a, score_b, created_by, '
    'created_at, finished_at')
_CLUB_POLL_ROW_COLUMNS = (
    'id, club_id, question, options, created_by, status, created_at')
_CLUB_EVENT_ROW_COLUMNS = (
    'id, club_id, title, starts_at, created_by, created_at')
_CLUB_TOURNAMENT_ROW_COLUMNS = (
    'id, club_id, name, starts_at, ends_at, status, created_by, '
    'created_at')
_CLUB_INVITE_ROW_COLUMNS = (
    'id, club_id, inviter, invitee, status, created_at')


def _club_join_failure_key(target):
    return f"club-join:{request.remote_addr or 'unknown'}:{target}"


def _club_join_lockout_response(key, max_failures=_CLUB_JOIN_MAX_FAILURES):
    # Resposta 429 pronta se o IP ja estourou as falhas neste alvo,
    # senao None. Espiar sem registrar: tentativa barrada nao
    # renova a propria trava. Beta 140: max_failures permite o
    # balde IP-wide do codigo (20) reusar a mesma resposta.
    if club_join_failures.peek_count(key, _CLUB_JOIN_FAILURE_WINDOW) \
            < max_failures:
        return None
    response = jsonify({"error": "Muitas tentativas incorretas. Aguarde alguns minutos e tente de novo."})
    response.headers['Retry-After'] = str(
        club_join_failures.retry_after(
            key, max_failures, _CLUB_JOIN_FAILURE_WINDOW)
        or _CLUB_JOIN_FAILURE_WINDOW)
    return response, 429


def _utcnow_naive():
    # Beta 128 (300#91): datetime.utcnow() depreciado fora; o banco
    # guarda UTC ingênuo ('YYYY-MM-DD HH:MM:SS'), então devolve o
    # mesmo formato sem tzinfo, sem mudar comparações existentes.
    import datetime as _dt
    return _dt.datetime.now(_dt.timezone.utc).replace(tzinfo=None)


def _lock_social_pair(conn, first, second):
    """Beta 298 (fluidez): trava de escopo do PAR social.

    Antes os POSTs sociais quentes usavam BEGIN IMMEDIATE, que no
    PostgreSQL vira UMA trava advisory global: pedido de amizade de
    um jogador esperava desafio/presente/DM de qualquer outro.
    Agora cada par trava so o proprio par (ordem alfabetica, sem
    ciclo). Bloquear/desfazer amizade tomam a MESMA trava do par,
    entao conferir bloqueio/amizade e gravar continua atomico.
    No SQLite begin_scoped_transaction e o BEGIN IMMEDIATE de sempre.
    """
    pair = sorted({str(first or '').lower(), str(second or '').lower()} - {''})
    if len(pair) == 2:
        begin_scoped_transaction(conn, f"social-pair:{pair[0]}:{pair[1]}")


def _canonical_username(conn, name):
    # Beta 128 (500#259): destinatário digitado com caixa/acento
    # diferente ('ANA' p/ conta 'Ana') resolve p/ o username real,
    # espelhando o login (NFC+casefold, acerto exato primeiro p/
    # gêmeas legadas). Sem conta, devolve o nome digitado.
    # Ciclo 10 (P0 PG): nome de caminho/query cru com NUL ia p/ o
    # SQL (500 no PG); tira o NUL como o text_field faz.
    if isinstance(name, str):
        name = name.replace('\x00', '')
    if not name:
        return name
    row = conn.execute(
        "SELECT username FROM users WHERE CAST(username AS TEXT) = CAST(? AS TEXT)",
        (name,)).fetchone()
    if row:
        return _as_text(row['username'])
    # Ciclo 9 (latencia): candidatos pelo indice de fold + fallback
    # NULL, reverificados em Python, ORDER BY username — a ordem
    # binaria da varredura antiga no SQLite (indice UNIQUE, BLOB
    # depois de texto; gemea ana/Ana: canonical 'ANA' segue 'Ana',
    # diferente do login por id). No PG a ordem antiga era
    # dependente de plano; agora e deterministica pela collation.
    wanted = username_fold(name)
    for r in conn.execute(
            "SELECT username FROM users "
            "WHERE username_fold = ? OR username_fold IS NULL "
            "ORDER BY username", (wanted,)):
        candidate = _as_text(r['username'])
        if username_fold(candidate) == wanted:
            return candidate
    return name

# Beta 157 (300#149, parcial): avatar base64 (ate ~1 MB por pessoa)
# voltava inteiro em toda lista social (ranking 100, amigos/clube
# ate 500). Mesmo contrato do /auth/me (Beta 156) e do estado da
# partida (Beta 138), adaptado p/ lista: cliente que ja tem as
# fotos devolve ?avatar_hashes=usuario:hash,usuario2:hash e cada
# entrada inalterada vem com avatar='' + avatar_unchanged=True,
# mantendo a copia local. Opt-in pela presenca do parametro: sem
# ele o payload e identico ao de antes (cliente atual nao muda) e
# o servidor nem hasheia centenas de fotos a toa. Com o parametro
# (mesmo vazio) cada entrada traz avatar_hash p/ o cliente guardar.
# Username valido nao tem ':' nem ',' (core/security); nome legado
# corrompido com esses caracteres so perde a omissao (foto integral),
# nunca quebra. Hash curto so p/ igualdade, nao e segredo nem prova
# de posse: quem nao podia ver a foto segue sem ver (auth/privacidade
# das rotas nao mudam).
_AVATAR_HASHES_MAX_CHARS = 32768  # ~600 pares usuario:hash
_AVATAR_HASHES_MAX_ENTRIES = 600
_AVATAR_HASH_RE = re.compile(r'[0-9a-f]{16}')


def _known_avatar_hashes():
    """Mapa usuario->hash conhecido do cliente, ou None sem opt-in.

    Par malformado (sem ':', hash fora do formato, nome gigante) e
    ignorado: aquela foto volta integral. Teto de tamanho/entradas
    p/ parametro gigante nao virar trabalho infinito."""
    raw = request.args.get('avatar_hashes')
    if raw is None:
        return None
    known = {}
    for pair in raw[:_AVATAR_HASHES_MAX_CHARS].split(
            ',', _AVATAR_HASHES_MAX_ENTRIES):
        if len(known) >= _AVATAR_HASHES_MAX_ENTRIES:
            break
        name, sep, digest = pair.rpartition(':')
        if not sep or not name or len(name) > 64:
            continue
        if _AVATAR_HASH_RE.fullmatch(digest) is None:
            continue
        known[name] = digest
    return known


def _avatar_fields(raw_avatar, known_hashes, username):
    """Campos de avatar de uma entrada social (Beta 157, 300#149).

    Sem opt-in (known_hashes None): so {'avatar': texto}, como
    antes. Com opt-in: soma avatar_hash/avatar_unchanged e omite a
    foto inalterada. Saneia 1x (BLOB/surrogate viram texto seguro)
    e so entao hasheia, igual a Beta 156; foto vazia tem hash vazio
    e nunca conta como inalterada (cliente nao fica com foto velha
    de quem removeu a foto)."""
    text = _as_text(raw_avatar)
    if known_hashes is None:
        return {"avatar": text}
    digest = hashlib.sha256(
        text.encode('utf-8', 'replace')).hexdigest()[:16] if text else ''
    unchanged = bool(digest) and known_hashes.get(username) == digest
    return {
        "avatar": '' if unchanged else text,
        "avatar_hash": digest,
        "avatar_unchanged": unchanged,
    }


def _stored_avatar_fields(stored_hash, known_hashes, username):
    """Beta 306: campos de avatar a partir do hash gravado, sem ler a foto.

    Mesmo contrato da fase 1 do ranking (Beta 305): sentinela '0' =
    sem foto confirmado; hash gravado igual ao do cliente = foto
    inalterada omitida; qualquer outro caso precisa da fase 2
    (_fill_pending_avatars) e o retorno diz isso no segundo valor.
    Quem nao tem a copia local nunca recebe omissao: sem hash igual
    ao gravado, a foto volta integral na fase 2."""
    if stored_hash == '0':
        return {"avatar": "", "avatar_hash": "", "avatar_unchanged": False}, False
    if stored_hash and known_hashes.get(username) == stored_hash:
        return {"avatar": "", "avatar_hash": stored_hash, "avatar_unchanged": True}, False
    return {"avatar": "", "avatar_hash": stored_hash, "avatar_unchanged": False}, True


def _fill_pending_avatars(conn, entries, pending, known_hashes):
    """Beta 306: fase 2 dos avatares — busca a foto so de quem faltou.

    pending: lista de (posicao em entries, id do usuario, username,
    hash gravado). Preenche cada entrada com _avatar_fields sobre o
    blob real e repara o hash gravado (digest certo, ou '0' de sem
    foto) quando ele difere — reparo unico por linha, na mesma
    transacao da leitura, idempotente entre chamadas concorrentes.
    Beta 306 (conferencia 5x, corrida): o UPDATE e guardado pelo
    hash lido na fase 1 — se outra requisicao trocou a foto (e ja
    gravou avatar+hash novos, Beta 305) entre a fase 1 e este
    reparo, o UPDATE casa 0 linhas e nao sobrescreve o hash novo
    com o digest da foto velha; o cliente recebe a foto desta
    leitura e a proxima chamada quente ve hash gravado != o dele
    e busca a integral de novo (sem omissao eterna)."""
    if not pending:
        return
    _ids = [p[1] for p in pending]
    _marks = ','.join('?' * len(_ids))
    _blobs = {r['id']: r['avatar'] for r in conn.execute(
        f"SELECT id, avatar FROM users WHERE id IN ({_marks})", _ids).fetchall()}
    for _pos, _uid, _uname, _stored in pending:
        _fields = _avatar_fields(_blobs.get(_uid, ''), known_hashes, _uname)
        entries[_pos].update(_fields)
        _target_hash = _fields['avatar_hash'] or '0'
        if _target_hash != _stored:
            conn.execute(
                "UPDATE users SET avatar_hash = ? WHERE id = ? "
                "AND COALESCE(CAST(avatar_hash AS TEXT), '') = ?",
                (_target_hash, _uid, _stored))


# Beta 47: última varredura de expirados do /notifications (ver a rota).
_last_notification_sweep = 0.0
# Beta 70: última varredura de expirados dos desafios diretos (ver a rota).
_last_direct_challenge_sweep = 0.0

def format_user_id(user_id: int) -> str:
    return f"#{int(user_id):02d}"

# Beta 47: a janela de presença (90 s) é o dobro do ping do cliente (45 s).
# Com janela igual ao intervalo, qualquer atraso de rede fazia o amigo piscar offline.
def is_user_online(conn, username: str) -> bool:
    # Beta 149 (500#263): quem ligou a presenca invisivel aparece
    # offline em toda superficie (perfil aqui; ranking/busca/amigos/
    # clube nas consultas abaixo; desafio direto responde o 404 de
    # offline). A linha de presenca segue existindo por dentro: fila
    # ranqueada e partida ativa nao dependem de aparecer online.
    if user_presence_invisible(conn, username):
        return False
    return conn.execute(
        # Beta 99: presença futura não é online para sempre (janela com teto).
        f"SELECT 1 FROM user_presence WHERE CAST(username AS TEXT) = CAST(? AS TEXT) AND julianday(CAST(last_seen_at AS TEXT)) BETWEEN julianday('now', '-{PRESENCE_ONLINE_WINDOW_SECONDS} seconds') AND julianday('now', '+{PRESENCE_FUTURE_TOLERANCE_SECONDS} seconds')",
        (username,)
    ).fetchone() is not None

# Beta 72: ids de rota <int:...> gigantes estouravam o bind do SQLite
# (OverflowError -> 500). Qualquer id fora da faixa de 32 bits não existe.
def _id_in_range(value) -> bool:
    return isinstance(value, int) and not isinstance(value, bool) and 1 <= value <= 2_147_483_647


def _offset_clamped(raw, maximum) -> int:
    """Offset de paginacao: valido canonico como sempre, alem do
    teto clamp no teto (pagina vazia, nao duplica a pagina 0 —
    ciclo 13), invalido 0 como sempre.

    Ciclo 14 (adversarial P3): o clamp do ciclo 13 fazia
    str.isdigit() + int() sem guarda — digito Unicode que
    isdigit() aceita e int() recusa (U+00B2, U+2460) e string
    com mais de 4300 digitos davam 500, e '+100001' nao casava
    o clamp e voltava a pagina 0 duplicando. Aqui so digito
    ASCII (com '+' e espacos nas pontas) acima do teto clampa,
    comparado por comprimento antes de qualquer int() de
    string gigante; forma nao-canonica dentro da faixa segue
    caindo no 0 documentado, como antes."""
    parsed = parse_bounded_integer(raw, 0, maximum)
    if parsed is not None:
        return parsed
    text = str(raw or '').strip()
    if text.startswith('+'):
        text = text[1:]
    if re.fullmatch(r'[0-9]+', text):
        digits = text.lstrip('0') or '0'
        limit = str(maximum)
        if len(digits) > len(limit) or (
                len(digits) == len(limit) and digits > limit):
            return maximum
    return 0


def _timestamp_expired(value, days):
    """Beta 115: timestamp do banco vencido há `days` dias?

    Ilegível (lixo/BLOB sem data) ou futuro além de 1 dia de tolerância
    conta como expirado (fail-closed) — padrão das guerras/enquetes da
    Beta 108, agora também em presente/convite.
    """
    import datetime as _dt
    text = _as_text(value).strip()
    parsed = None
    for fmt in ('%Y-%m-%d %H:%M:%S', '%Y-%m-%dT%H:%M:%S', '%Y-%m-%d'):
        try:
            parsed = _dt.datetime.strptime(text[:19], fmt)
            break
        except ValueError:
            continue
    if parsed is None:
        return True
    now = _utcnow_naive()
    return parsed < now - _dt.timedelta(days=days) or parsed > now + _dt.timedelta(days=1)


def _welcome_coins_locked(conn, username) -> int:
    """Beta 121 (anti-farm de alts): moedas iniciais ainda não transferíveis.

    O cadastro grava a marca `welcome_coins:<nick>` em server_state
    (instante:valor). Nas primeiras 24 h, esse valor não sai por
    doação ao cofre nem presente — era o ciclo cadastrar (100 moedas)
    -> doar/presentear -> excluir -> recriar, que cunhava sem teto.
    Gastar na loja/nome/clube não é afetado, e moeda ganha depois
    (acima do valor travado) transfere normalmente. Sem marca (conta
    antiga ou via Google) nada trava. Marca ilegível ou no futuro
    distante é regravada para agora (fail-closed por 24 h, não eterno,
    mesmo padrão da marca do top-up do reset). Quem chama já está em
    transação de escrita (presente/doação), então curar aqui é seguro.
    """
    row = conn.execute(
        "SELECT value FROM server_state WHERE key = ?",
        (f"welcome_coins:{username.casefold()}",)).fetchone()
    if not row:
        return 0
    raw = _as_text(row['value'])
    stamp_text, _, amount_text = raw.partition(':')
    try:
        stamp = float(stamp_text)
    except (TypeError, ValueError, OverflowError):
        stamp = None
    if stamp is not None and not (stamp == stamp and abs(stamp) != float('inf')):
        stamp = None
    amount = max(0, min(_safe_int(amount_text, WELCOME_COINS_MAX_LOCKED),
                        WELCOME_COINS_MAX_LOCKED))
    now = time.time()
    if stamp is None or stamp > now + WELCOME_COINS_FUTURE_TOLERANCE_SECONDS:
        conn.execute(
            "UPDATE server_state SET value = ? WHERE key = ?",
            (f"{now:.3f}:{amount}", f"welcome_coins:{username.casefold()}"))
        return amount
    return amount if now - stamp < WELCOME_COINS_LOCK_SECONDS else 0


# Beta 72: JSON corrompido (inventário/opções/histórico) não derruba a rota.
def _safe_json_list(value):
    try:
        parsed = json.loads(value or '[]')
    except (ValueError, TypeError):
        return []
    return parsed if isinstance(parsed, list) else []




def _finite_float(value, default=0.0):
    # Beta 85: SUM corrompido pode virar inf (REAL) ou estourar OverflowError
    # no float() — placar/pontos não-finitos voltam ao padrão (sem Infinity
    # no JSON e sem troféu pago ao clube errado).
    try:
        number = float(value)
    except (TypeError, ValueError, OverflowError):
        return default
    return number if number == number and abs(number) != float('inf') else default


# Beta 72: escapar curingas do LIKE na busca de clubes (% _ \ literais).
def _like_escape(text):
    return text.replace('\\', '\\\\').replace('%', '\\%').replace('_', '\\_')


# Beta 107 (300#64): variantes acentuadas da primeira letra, para a busca
# sem acento achar 'João'/'Ângela' mesmo quando o cliente digitou sem
# acento — o LIKE do SQLite não dobra acentos (só ASCII) e o PostgreSQL
# também não. A chave é a letra sem acento; o valor inclui a letra crua.
_ACCENT_VARIANTS = {
    'a': ('a', 'à', 'á', 'â', 'ã', 'ä', 'å'),
    'e': ('e', 'è', 'é', 'ê', 'ë'),
    'i': ('i', 'ì', 'í', 'î', 'ï'),
    'o': ('o', 'ò', 'ó', 'ô', 'õ', 'ö'),
    'u': ('u', 'ù', 'ú', 'û', 'ü'),
    'c': ('c', 'ç'),
    'n': ('n', 'ñ'),
    'y': ('y', 'ý', 'ÿ'),
}


def _fold_accents(text):
    """Beta 107 (300#64): dobra acentos e caixa ('João' -> 'joao') para
    comparar busca e nome no Python. NFKD separa o acento da letra e o
    filtro tira as marcas de combinação; casefold dobra a caixa."""
    import unicodedata
    return ''.join(
        ch for ch in unicodedata.normalize('NFKD', text or '')
        if not unicodedata.combining(ch)).casefold()


def _refund_gift_to_sender(conn, gift, sender=None) -> int:
    """Beta 142 (300#94): estorno de presente numa fonte so.

    Antes o mesmo UPDATE clampado era copiado em 6 sitios (expiracao
    no /notifications, duplicatas, respond expirado/recusado/aceito
    e cancelamento). Devolve o valor estornado; quem chama ja
    reivindicou a transicao do presente (rowcount conferido), entao
    o estorno nunca sai duas vezes pelo mesmo presente."""
    sender_name = _as_text(sender if sender is not None else (gift['sender'] if 'sender' in gift.keys() else ''))
    if sender_name == 'Capybara Chess':
        return 0
    # Ciclo 3 (P11): estorno na moeda PAGA (preco-duplo nao vira penta).
    _penta = _gift_paid_penta(gift['item_id'], gift['item_price'],
                              gift['fee'], SHOP_ITEMS, PENTACOIN_ITEMS)
    refunded = _gift_refund_amount(
        gift['item_id'], gift['item_price'], gift['fee'],
        PENTACOIN_ITEMS if _penta else SHOP_ITEMS,
        fee_cap=1 if _penta else 50)
    _column = "pentacoins" if _penta else "coins"
    conn.execute(
        # Ciclo 10: clamp int4 (idem moedas).
        "UPDATE users SET " + _column +
        " = CASE WHEN COALESCE(CAST(" + _column +
        " AS INTEGER), 0) > 2147483647 - ? THEN 2147483647 "
        "ELSE COALESCE(CAST(" + _column +
        " AS INTEGER), 0) + ? END "
        "WHERE CAST(username AS TEXT) = CAST(? AS TEXT)",
        (refunded, refunded, _as_text(sender) if sender is not None
         else _as_text(gift['sender'])))
    # Volta 1 da 350: presente de camarcoins com fee=0 só nasce
    # usando o Vale Presente sem Taxa (send_gift; o próprio vale e
    # presente pentacoin pagam taxa normal). Se o presente não foi
    # aceito — recusa, cancelamento, expiração, duplicata, bloqueio,
    # todos passam por aqui com a transição já reivindicada — o
    # benefício nunca se realizou e a carga volta ao remetente.
    # Não cunha nada: a taxa de 50 nunca foi cobrada nem estornada.
    if (not _penta and _safe_int(gift['fee'], -1) == 0
            and _as_text(gift['item_id']) != 'util_gift_fee_voucher'):
        restore_charge(conn, sender_name, 'util_gift_fee_voucher')
    if refunded:
        _bal = conn.execute(
            f"SELECT {_column} AS balance FROM users WHERE "
            "CAST(username AS TEXT) = CAST(? AS TEXT)",
            (sender_name,)).fetchone()
        _record_ledger(conn, sender_name,
                       'pentacoins' if _penta else 'camarcoins',
                       refunded,
                       _safe_int(_bal['balance']) if _bal else 0,
                       'gift_refund', 'gift_request',
                       gift['id'] if 'id' in gift.keys() else '',
                       detail=_as_text(gift['item_id']))
    return refunded


def are_friends(conn, first_user: str, second_user: str) -> bool:
    row = conn.execute("""
        SELECT 1 FROM friend_requests
        WHERE CAST(status AS TEXT) = 'accepted' AND (
            (CAST(sender AS TEXT) = CAST(? AS TEXT) AND CAST(recipient AS TEXT) = CAST(? AS TEXT)) OR (CAST(sender AS TEXT) = CAST(? AS TEXT) AND CAST(recipient AS TEXT) = CAST(? AS TEXT))
        )
    """, (first_user, second_user, second_user, first_user)).fetchone()
    return row is not None

@social_bp.route('/ranking/search', methods=['GET'])
@rate_limit(max_requests=SOCIAL_READ_RATE_LIMIT, window_seconds=SOCIAL_RATE_WINDOW_SECONDS)
def ranking_search():
    """Beta 294: pesquisa nick nos ranks. Acesso: publico.

    Beta 297 (relato do Gabriel: pesquisando o nome nao aparecia):
    o padrao LIKE apagava '_' e '%' do termo em vez de escapar --
    nick com underscore (gui_conta) nunca casava, no SQLite e no
    PostgreSQL. Agora usa o _like_escape unico com ESCAPE, igual a
    busca de amigos. Tambem: segunda passada sem acento (buscar
    'joao' acha 'Joao' com til, como em /users/search) e a busca
    Bermuda nao exige perfil classico no modo (quem nunca jogou
    Bermuda naquele ritmo sumia da busca; entra com o rating
    inicial 400, que e o que a tela mostraria ao abrir o modo).
    """
    # Ciclo 10 (P0 PG): NUL no termo ia p/ o LIKE (500 no PG).
    q = _as_text(request.args.get('q')).replace('\x00', '').strip()[:40]
    kind = _as_text(request.args.get('kind')) or 'online'
    mode = _as_text(request.args.get('mode')) or 'rapid'
    if len(q) < 2:
        return jsonify({'results': []})
    like = '%' + _like_escape(q) + '%'
    bermuda = kind == 'bermuda' and mode in ('bullet', 'blitz', 'rapid')

    def _query(conn, where, params):
        if bermuda:
            # Ciclo 4: busca Bermuda no MESMO universo da lista
            # (users LEFT JOIN classic_profiles, efetivo 400 sem
            # perfil, desempate MIN(id)) — antes o rank contava
            # perfis crus (fantasma deslocava todo mundo, empate
            # dizia o mesmo rank p/ todos e a lista numerava
            # 11/12/13). Rank = 1 + quem esta a frente pela mesma
            # expressao agrupada.
            _grouped = (
                "SELECT CAST(u.username AS TEXT) AS username, "
                "MIN(u.id) AS uid, "
                "MAX(CAST(u.display_name AS TEXT)) AS display_name, "
                "MAX(CAST(u.active_banner AS TEXT)) AS active_banner, "
                "MAX(CAST(u.active_frame AS TEXT)) AS active_frame, "
                "MAX(CAST(u.active_name_effect AS TEXT)) "
                "AS active_name_effect, "
                f"COALESCE(MAX(CAST(cp.rating AS INTEGER)), {BERMUDA_SEED_RATING}) AS rating "
                "FROM users u LEFT JOIN classic_profiles cp "
                "ON CAST(cp.username AS TEXT) = CAST(u.username AS TEXT) "
                "AND CAST(cp.mode AS TEXT) = ? "
                f"WHERE {_PUBLIC_VISIBLE_U} "
                "GROUP BY CAST(u.username AS TEXT)")
            # Ciclo 6: o rank reagrupava TODOS os usuarios por linha
            # que casava (a 2a passada casa a letra inicial inteira:
            # segundos por busca). Universo materializado 1x, casa +
            # ordena + limita (<=20) primeiro e so entao conta quem
            # esta a frente de cada finalista na CTE materializada.
            # AS MATERIALIZED: SQLite >=3.35 e Postgres >=12; o
            # tradutor deixa passar. Payload identico.
            return conn.execute(
                "WITH g AS MATERIALIZED (" + _grouped + "), "
                "m AS (SELECT username, uid, display_name, active_banner, "
                "active_frame, active_name_effect, rating FROM g "
                # where vem com alias u. (ramo online); aqui e g.
                f"WHERE {where.replace('u.', 'g.')} "
                "ORDER BY g.rating DESC, g.uid ASC "
                f"LIMIT {RANKING_SEARCH_LIMIT}) "
                "SELECT m.username, m.display_name, m.active_banner, "
                "m.active_frame, m.active_name_effect, m.rating, "
                "(SELECT COUNT(*) FROM g AS g2 "
                "WHERE g2.rating > m.rating "
                "OR (g2.rating = m.rating AND g2.uid < m.uid)) + 1 "
                "AS rank "
                "FROM m ORDER BY m.rating DESC, m.uid ASC",
                (mode, *params)).fetchall()
        # Ciclo 1: busca online usa o rating DO MODO, igual a lista
        # (antes era o global: posicao/rating contradiziam a lista).
        _mode = mode if mode in ('bullet', 'blitz', 'rapid') else 'blitz'
        _eff = ("COALESCE((SELECT op.rating FROM online_profiles op "
                "WHERE CAST(op.username AS TEXT) = CAST({a}.username AS TEXT) "
                f"AND CAST(op.mode AS TEXT) = '{_mode}'), {{a}}.rating)")
        # Ciclo 3 (P1): rank da busca = posicao na lista — desempate
        # por id (antes empate dizia o mesmo rank p/ todos e a lista
        # numerava 1/2/3) e rating efetivo NULL fora dos dois lados
        # (antes a busca punha rank 1 em quem a lista nem mostrava).
        # Ciclo 6: idem Bermuda — rating efetivo calculado 1x por
        # conta na CTE materializada (sem a palavra, o SQLite
        # recalculava por finalista), casa/limita antes de contar
        # rank. A escolha de gemea segue a subquery escalar de
        # sempre (JOIN cru mudaria a semantica em base suja).
        # Ciclo 7 (busca magra, relatorio ranking §5): a CTE so
        # materializa (id, rating, is_match) — o WHERE de sempre
        # vira flag calculado na varredura, sem carregar
        # display/banner/frame de todas as contas; identidade so
        # dos <=20 finalistas, buscada por id. Payload identico
        # (fixture suja do relatorio: 33/33).
        return conn.execute(
            "WITH eff AS MATERIALIZED ("
            "SELECT id, CAST(eff_raw AS INTEGER) AS rating, "
            "is_match FROM ("
            "SELECT u.id, "
            f"{_eff.format(a='u')} AS eff_raw, "
            f"CASE WHEN ({where}) THEN 1 ELSE 0 END AS is_match "
            f"FROM users u WHERE {_PUBLIC_VISIBLE_U}) AS _raw "
            "WHERE eff_raw IS NOT NULL), "
            "m AS (SELECT id, rating FROM eff "
            "WHERE is_match = 1 "
            "ORDER BY eff.rating DESC, eff.id ASC "
            f"LIMIT {RANKING_SEARCH_LIMIT}) "
            "SELECT u.username, u.display_name, u.active_banner, "
            "u.active_frame, u.active_name_effect, m.rating, "
            "(SELECT COUNT(*) FROM eff AS e2 "
            "WHERE e2.rating > m.rating "
            "OR (e2.rating = m.rating AND e2.id < m.id)) + 1 AS rank "
            "FROM m JOIN users u ON u.id = m.id "
            "ORDER BY m.rating DESC, m.id ASC",
            params).fetchall()

    with get_db() as conn:
        rows = _query(
            conn,
            "(LOWER(CAST(u.username AS TEXT)) LIKE LOWER(?) ESCAPE '\\' "
            "OR LOWER(CAST(u.display_name AS TEXT)) LIKE LOWER(?) ESCAPE '\\')",
            (like, like))
        if len(rows) < RANKING_SEARCH_LIMIT:
            # Segunda passada sem acento, mesmo desenho de
            # /users/search: candidatos pela primeira letra (com
            # variantes) e filtro dobrado em Python.
            folded = _fold_accents(q)
            first_variants = _ACCENT_VARIANTS.get(
                folded[:1], (folded[:1],)) if folded else ()
            if first_variants:
                marks = sql_placeholders(len(first_variants))
                extra = _query(
                    conn,
                    "(LOWER(SUBSTR(CAST(u.username AS TEXT), 1, 1)) "
                    f"IN ({marks}) "
                    "OR LOWER(SUBSTR(CAST(u.display_name AS TEXT), 1, 1)) "
                    f"IN ({marks}))",
                    (*first_variants, *first_variants))
                seen = {_as_text(r['username']) for r in rows}
                rows = list(rows)
                for row in extra:
                    if len(rows) >= RANKING_SEARCH_LIMIT:
                        break
                    if _as_text(row['username']) in seen:
                        continue
                    if (folded in _fold_accents(_as_text(row['username']))
                            or folded in _fold_accents(_as_text(row['display_name']))):
                        rows.append(row)
                        seen.add(_as_text(row['username']))
    return jsonify({'results': [{
        'username': _as_text(r['username']),
        'display_name': _as_text(r['display_name']) or _as_text(r['username']),
        'active_banner': _as_text(r['active_banner']),
        'active_frame': _as_text(r['active_frame']),
        'active_name_effect': _as_text(r['active_name_effect'])
        if _as_text(r['active_name_effect']) in NAME_EFFECT_ITEMS else '',
        'rating': _safe_int(r['rating'], 400), 'rank': _safe_int(r['rank'], 0),
    } for r in rows]})


@social_bp.route('/ranking/online', methods=['GET'])
@rate_limit(max_requests=300, window_seconds=60)
def ranking_online():
    """Ranking online (top 100) com presenca e posicao de quem consulta. Acesso: publico; posicao
    propria so com sessao.
    """
    current_user = session.get('username')
    mode = _as_text(request.args.get('mode')) or 'blitz'
    if mode not in ('bullet', 'blitz', 'rapid'):
        mode = 'blitz'
    # Beta 305: com opt-in de hashes, a consulta le so o avatar_hash
    # gravado (16 chars) em vez do blob da foto de cada linha; as
    # fotos de quem mudou (ou sem hash gravado) vem depois, so pelos
    # ids que faltam. Sem opt-in, le o blob como antes.
    known_hashes = _known_avatar_hashes()  # Beta 157 (300#149)
    _avatar_col = 'u.avatar' if known_hashes is None else 'u.avatar_hash'
    with get_db() as conn:
        # Ciclo 7 (relatorio ranking §1): lista + total + minha
        # posicao/banner numa SQL so. eff materializa (id, rating
        # efetivo, is_me) 1x — a subquery escalar que escolhe o
        # perfil e a mesma de sempre (gemea TEXT+BLOB escolhe
        # igual; indice cobrindo em online_profiles trocaria a
        # gemea e NAO entra — decisao do Gabriel). top corta 100
        # com COUNT(*) OVER () (total); detalhe (nome/avatar/capa/
        # moldura/selo/presenca) so dos 100 (ciclo 4); a linha
        # meta traz minha linha (menor id, como a consulta antiga
        # pelo indice cast) + quantos estao a frente contados na
        # CTE materializada, sem 2a varredura de users/online_
        # profiles. Fora do top: 3 -> 2 SQL (com auth); payload
        # byte-identico (fixture suja do relatorio: 360/360).
        # AS MATERIALIZED: SQLite >=3.35 e Postgres >=12, mesmo
        # precedente da busca do ciclo 6. Ciclo 8: os NULL mine_*/
        # ahead sao de UNION direto (NULL adapta ao outro ramo no
        # PG, provado na auditoria Postgres) — sem CAST de proposito,
        # diferente dos NULL em subquery do Bermuda/desafios/amigos.
        rows = conn.execute(f"""
            WITH eff AS MATERIALIZED (
                SELECT u.id,
                       COALESCE((SELECT op.rating FROM online_profiles op
                                 WHERE CAST(op.username AS TEXT) = CAST(u.username AS TEXT)
                                   AND CAST(op.mode AS TEXT) = '{mode}'),
                                u.rating) AS rating,
                       CASE WHEN CAST(u.username AS TEXT) = CAST(? AS TEXT)
                            THEN 1 ELSE 0 END AS is_me
                FROM users u WHERE {_PUBLIC_VISIBLE_U}),
            top100 AS (SELECT id, rating, COUNT(*) OVER () AS total_players
                    FROM eff WHERE rating IS NOT NULL
                    ORDER BY CAST(rating AS INTEGER) DESC, id ASC
                    LIMIT {ONLINE_RANKING_LIMIT}),
            mine AS (SELECT id, rating,
                            CAST(rating AS INTEGER) AS rating_cast
                     FROM eff WHERE is_me = 1
                     ORDER BY id ASC LIMIT 1)
            SELECT kind, id, username, display_name, rating,
                   avatar_value, active_frame, active_banner,
                   active_name_effect, show_seal,
                   seal, online, total_players,
                   mine_id, mine_rating, mine_cast, ahead
            FROM (
                SELECT 'player' AS kind, t.id, u.username,
                       u.display_name, t.rating,
                       {_avatar_col} AS avatar_value,
                       u.active_frame, u.active_banner,
                       u.active_name_effect, u.show_seal,
                       (SELECT a.seal FROM achievements a WHERE CAST(a.username AS TEXT) = CAST(u.username AS TEXT) AND CAST(a.seal AS TEXT) IN ('C','FM','G','GM','I','IM','M','NM','P','SP','ST') AND CAST(a.earned_at AS TEXT) <= datetime('now', '+1 day') ORDER BY CAST(a.earned_at AS TEXT) DESC LIMIT 1) AS seal,  -- Beta 346 juiz: whitelist dos 11 na subconsulta (MD/RF recente nao apaga selo valido anterior)
                       CASE WHEN EXISTS (SELECT 1 FROM user_presence p WHERE CAST(p.username AS TEXT) = CAST(u.username AS TEXT) AND julianday(CAST(p.last_seen_at AS TEXT)) BETWEEN julianday('now', '-{PRESENCE_ONLINE_WINDOW_SECONDS} seconds') AND julianday('now', '+{PRESENCE_FUTURE_TOLERANCE_SECONDS} seconds')) AND NOT (u.presence_invisible IS NOT NULL AND LOWER(TRIM(CAST(u.presence_invisible AS TEXT))) NOT IN ('', '0', '0.0', 'false', 'nao', 'não', 'no')) THEN 1 ELSE 0 END AS online,
                       t.total_players,
                       NULL AS mine_id, NULL AS mine_rating,
                       NULL AS mine_cast, NULL AS ahead
                FROM top100 t JOIN users u ON u.id = t.id
                UNION ALL
                SELECT 'meta', NULL, NULL, NULL, NULL, NULL, NULL,
                       NULL, NULL, NULL, NULL, NULL, NULL,
                       (SELECT id FROM mine),
                       (SELECT rating FROM mine),
                       (SELECT rating_cast FROM mine),
                       (SELECT COUNT(*) FROM eff e, mine m
                        WHERE CAST(e.rating AS INTEGER) > m.rating_cast
                           OR (CAST(e.rating AS INTEGER) = m.rating_cast
                               AND e.id < m.id))
            ) AS _poll
            ORDER BY kind DESC, CAST(rating AS INTEGER) DESC, id ASC
        """, (current_user,)).fetchall()
        # meta sempre vem (mesmo ranking vazio); players na ordem
        # da lista. total = o do 1o player, ou 0 sem players.
        _meta = next((r for r in rows if r['kind'] == 'meta'), None)
        rows = [r for r in rows if r['kind'] == 'player']

        ranking = []
        user_rank = None
        user_mode_rating = None  # Ciclo 1: banner mostra o rating do modo
        _pending_avatar = []  # Beta 305: (posicao, id, username, hash gravado) p/ buscar a foto depois
        for idx, row in enumerate(rows, 1):
            uname = _as_text(row['username'])  # Beta 94: BLOB não derruba o ranking
            _raw_seal = _as_text(row['seal'])
            seal = _raw_seal if (_safe_int(row['show_seal'], 0) == 1 and _raw_seal in BOT_SEALS) else ''  # Beta 346: MD/RF fora do ranking  # Beta 99 (500#239): selo oculto não vaza no ranking
            if known_hashes is None:
                avatar_fields = _avatar_fields(row['avatar_value'], None, uname)  # Beta 94/157 (300#149)
            else:
                # Beta 305/306: hash gravado igual ao do cliente = foto nao
                # lida; diferente/vazio = busca o blob na fase 2 abaixo
                # (helper unico _stored_avatar_fields/_fill_pending_avatars).
                _stored = _as_text(row['avatar_value'])
                avatar_fields, _needs_blob = _stored_avatar_fields(_stored, known_hashes, uname)
                if _needs_blob:
                    _pending_avatar.append((idx - 1, row['id'], uname, _stored))

            ranking.append({
                "rank": idx,
                "user_id": row['id'],
                "formatted_id": format_user_id(row['id']),
                "username": uname,
                "display_name": _as_text(row['display_name']) or uname,  # Beta 94
                # Beta 86: rating em texto no banco não vaza como string no payload.
                "rating": _safe_int(row['rating'], 400),
                **avatar_fields,  # Beta 94/157 (300#149); Beta 305: fase 2 preenche quem faltava
                "active_frame": _as_text(row['active_frame']),  # Beta 94
                "active_banner": _as_text(row['active_banner']),  # Beta 94
                # Beta 358: nome colorido equipado no ranking.
                "active_name_effect": _as_text(row['active_name_effect'])
                if _as_text(row['active_name_effect'])
                in NAME_EFFECT_ITEMS else "",
                "seal": seal,
                # Beta 134 (500#264): sem campo calibrated — a
                # calibracao nao existe mais e o flag so vazava
                # estado interno no ranking publico.
                "online": bool(_safe_int(row['online'], 0))  # Beta 90
            })
            if current_user and uname == current_user:
                # Gemeas no top: vale a ultima ocorrencia (loop
                # sobrescreve), como antes do fundido.
                user_rank = idx
                user_mode_rating = _safe_int(row['rating'], 400)
        _fill_pending_avatars(conn, ranking, _pending_avatar, known_hashes)  # Beta 305/306: so as fotos que faltam, pelos ids, com reparo unico
        total_players = rows[0]['total_players'] if rows else 0  # Beta 316: total ja veio na SELECT do ranking; sem linhas ranqueadas, 0 por definicao
        if current_user and user_rank is None and _meta is not None:
            # Fora do top: minha linha ja veio na linha meta do
            # fundido. Se o rating gravado for texto corrompido e
            # o saneado (_safe_int, Beta 86) divergir do CAST, cai
            # no COUNT legado com o valor saneado (fallback
            # Beta 325 mantido) — 1 SQL extra so nesse caso raro,
            # payload identico. Ciclo 1: rating DO MODO.
            mine = {'id': _meta['mine_id'],
                    'rating': _meta['mine_rating'],
                    'rating_cast': _meta['mine_cast'],
                    'ahead': _meta['ahead']}
            if mine['id'] is not None and mine['rating'] is not None:
                user_mode_rating = _safe_int(mine['rating'], 400)
                _saneado = user_mode_rating  # Beta 86: compara com o rating saneado (texto cru não conta certo)
                if _saneado == mine['rating_cast']:
                    user_rank = mine['ahead'] + 1
                else:
                    _eff = ("COALESCE((SELECT op.rating FROM online_profiles op "
                            "WHERE CAST(op.username AS TEXT) = CAST({a}.username AS TEXT) "
                            f"AND CAST(op.mode AS TEXT) = '{mode}'), {{a}}.rating)")
                    ahead = conn.execute(
                        f"SELECT COUNT(*) AS n FROM users u2 WHERE CAST({_eff.format(a='u2')} AS INTEGER) > ? OR (CAST({_eff.format(a='u2')} AS INTEGER) = ? AND u2.id < ?)", (_saneado, _saneado, mine['id'])  # Beta 95: mesmo desempate por id do ORDER BY
                    ).fetchone()['n']
                    user_rank = ahead + 1

    return jsonify({
        "success": True,
        "ranking": ranking,
        "current_user_rank": user_rank,
        "current_user_rating": user_mode_rating,  # Ciclo 1: rating do modo p/ banner
        "total_players": total_players
    })

@social_bp.route('/users/search', methods=['GET'])
@rate_limit(max_requests=30, window_seconds=60)
def search_users():
    """Busca jogadores por prefixo do nick/nome ou #id. Acesso: logado; busca curta recebe lista
    vazia.
    """
    username = session.get('username') or ''
    # Ciclo 10 (P0 PG): idem /clubs/list — NUL no termo ia p/ o
    # LIKE e derrubava a busca no PostgreSQL.
    # Ciclo 15 (P3): termo truncado em 40, mesmo teto do ranking
    # — sem teto, 50 mil letras estouravam o LIKE do SQLite
    # (500 'pattern too complex'; PG nao tem o teto, divergencia
    # so-SQLite). Nick/display tem dezenas de caracteres: termo
    # maior nao casa ninguem e o resultado normal nao muda.
    # '#'+39 digitos cai na lista vazia do ramo #id, como antes.
    query = request.args.get('query', '').replace('\x00', '').strip()[:40]
    if not username or not query:
        return jsonify({"users": []})
    # Beta 131 (500#240): prefixo de 1 caractere enumerava a base
    # (top 10 por rating de cada letra). Minimo de 2; busca por
    # #id segue ('#5' tem 2 caracteres). Sem erro: lista vazia.
    if len(query) < 2:
        return jsonify({"users": []})

    id_match = re.fullmatch(r'#?(\d+)', query)
    # Beta 72: # com dígitos demais não quebra (conversão/bind estouravam).
    if id_match and (len(id_match.group(1)) > 10
                     or int(id_match.group(1)) > 2_147_483_647):
        return jsonify({"users": []})
    # Beta 306: com opt-in, as consultas leem so o avatar_hash gravado
    # (padrao da Beta 305 no ranking); sem opt-in, o blob como antes.
    known_hashes = _known_avatar_hashes()  # Beta 157 (300#149)
    _avatar_col = 'u.avatar' if known_hashes is None else 'u.avatar_hash AS avatar_hash'
    with get_db() as conn:
        if id_match and query.startswith('#'):
            rows = conn.execute(f"""
                SELECT u.id, u.username, u.display_name, u.rating, {_avatar_col}, u.active_banner, u.active_frame, u.active_name_effect,
                       CASE WHEN EXISTS (SELECT 1 FROM user_presence p WHERE CAST(p.username AS TEXT) = CAST(u.username AS TEXT) AND julianday(CAST(p.last_seen_at AS TEXT)) BETWEEN julianday('now', '-{PRESENCE_ONLINE_WINDOW_SECONDS} seconds') AND julianday('now', '+{PRESENCE_FUTURE_TOLERANCE_SECONDS} seconds')) AND NOT (u.presence_invisible IS NOT NULL AND LOWER(TRIM(CAST(u.presence_invisible AS TEXT))) NOT IN ('', '0', '0.0', 'false', 'nao', 'não', 'no')) THEN 1 ELSE 0 END AS online  -- Beta 124: EXISTS, gemea TEXT+BLOB nao duplica; Beta 149 (500#263): invisivel aparece offline (lixo nao-vazio = invisivel, fail-closed)
                FROM users u
                WHERE u.id = ?
                  AND NOT EXISTS (SELECT 1 FROM user_blocks ub
                                  WHERE CAST(ub.blocker AS TEXT) = CAST(u.username AS TEXT)
                                    AND CAST(ub.blocked AS TEXT) = CAST(? AS TEXT))
                  AND ({_PUBLIC_VISIBLE_U})
                ORDER BY u.id ASC LIMIT 10
            """, (int(id_match.group(1)), username)).fetchall()
        elif id_match:
            rows = conn.execute(f"""
                SELECT u.id, u.username, u.display_name, u.rating, {_avatar_col}, u.active_banner, u.active_frame, u.active_name_effect,
                       CASE WHEN EXISTS (SELECT 1 FROM user_presence p WHERE CAST(p.username AS TEXT) = CAST(u.username AS TEXT) AND julianday(CAST(p.last_seen_at AS TEXT)) BETWEEN julianday('now', '-{PRESENCE_ONLINE_WINDOW_SECONDS} seconds') AND julianday('now', '+{PRESENCE_FUTURE_TOLERANCE_SECONDS} seconds')) AND NOT (u.presence_invisible IS NOT NULL AND LOWER(TRIM(CAST(u.presence_invisible AS TEXT))) NOT IN ('', '0', '0.0', 'false', 'nao', 'não', 'no')) THEN 1 ELSE 0 END AS online  -- Beta 124: EXISTS, gemea TEXT+BLOB nao duplica; Beta 149 (500#263): invisivel aparece offline (lixo nao-vazio = invisivel, fail-closed)
                FROM users u
                WHERE (u.id = ? OR LOWER(TRIM(CAST(u.username AS TEXT))) = LOWER(TRIM(CAST(? AS TEXT))) OR LOWER(TRIM(CAST(u.display_name AS TEXT))) = LOWER(TRIM(CAST(? AS TEXT))))
                  AND NOT EXISTS (SELECT 1 FROM user_blocks ub
                                  WHERE CAST(ub.blocker AS TEXT) = CAST(u.username AS TEXT)
                                    AND CAST(ub.blocked AS TEXT) = CAST(? AS TEXT))
                  AND ({_PUBLIC_VISIBLE_U})
                -- Beta 132 (500#241): id exato primeiro, username exato depois.
                -- Ciclo 8: busca #id/numerica respeita o mesmo bloqueio
                -- da busca por texto (quem bloqueou quem busca some).
                ORDER BY CASE WHEN u.id = ? THEN 0 WHEN LOWER(CAST(u.username AS TEXT)) = LOWER(?) THEN 1 ELSE 2 END, u.id ASC LIMIT 10
            """, (int(id_match.group(1)), query, query, username, int(id_match.group(1)), query)).fetchall()
        else:
            # Beta 107 (300#63): o escape de LIKE agora usa o helper único
            # _like_escape (antes era uma cópia inline que divergia dele).
            # Beta 296: busca por TRECHO (como a dos ranks), nao so
            # prefixo — nick exato nao aparecia quando o nome gravado
            # tinha qualquer coisa antes (espaco legado etc.) e o
            # jogador so conhecia o meio do nick. Exato (username ou
            # display, sem caixa/espacos nas pontas) vem primeiro.
            # Quem bloqueou quem busca nao aparece (privacidade).
            # Beta 297: a propria conta aparece (cliente marca
            # "Voce" sem Adicionar/Desafiar) — buscar o proprio
            # nick e nao achar nada parecia bug pro Gabriel.
            contains = '%' + _like_escape(query) + '%'
            rows = conn.execute(f"""
                SELECT u.id, u.username, u.display_name, u.rating, {_avatar_col}, u.active_banner, u.active_frame, u.active_name_effect,
                       CASE WHEN EXISTS (SELECT 1 FROM user_presence p WHERE CAST(p.username AS TEXT) = CAST(u.username AS TEXT) AND julianday(CAST(p.last_seen_at AS TEXT)) BETWEEN julianday('now', '-{PRESENCE_ONLINE_WINDOW_SECONDS} seconds') AND julianday('now', '+{PRESENCE_FUTURE_TOLERANCE_SECONDS} seconds')) AND NOT (u.presence_invisible IS NOT NULL AND LOWER(TRIM(CAST(u.presence_invisible AS TEXT))) NOT IN ('', '0', '0.0', 'false', 'nao', 'não', 'no')) THEN 1 ELSE 0 END AS online  -- Beta 124: EXISTS, gemea TEXT+BLOB nao duplica; Beta 149 (500#263): invisivel aparece offline (lixo nao-vazio = invisivel, fail-closed)
                FROM users u
                WHERE (u.username LIKE ? ESCAPE '\\' COLLATE NOCASE
                      OR u.display_name LIKE ? ESCAPE '\\' COLLATE NOCASE)
                  AND NOT EXISTS (SELECT 1 FROM user_blocks ub
                                  WHERE CAST(ub.blocker AS TEXT) = CAST(u.username AS TEXT)
                                    AND CAST(ub.blocked AS TEXT) = CAST(? AS TEXT))
                  AND ({_PUBLIC_VISIBLE_U})
                ORDER BY CASE WHEN LOWER(TRIM(CAST(u.username AS TEXT))) = LOWER(TRIM(CAST(? AS TEXT)))
                               OR LOWER(TRIM(CAST(u.display_name AS TEXT))) = LOWER(TRIM(CAST(? AS TEXT)))
                              THEN 0 ELSE 1 END,
                         CAST(u.rating AS INTEGER) DESC LIMIT 10
            """, (contains, contains, username, query, query)).fetchall()
            if len(rows) < 10:
                # Beta 107 (300#64): segunda passada sem acento — o LIKE
                # acima não acha 'João Costa' buscando 'joao' (o NOCASE do
                # SQLite só dobra ASCII). Candidatos pela primeira letra
                # (com variantes acentuadas) e filtro exato em Python, sem
                # trazer a tabela inteira; completa até 10 sem repetir.
                folded = _fold_accents(query)
                first_variants = _ACCENT_VARIANTS.get(
                    folded[:1], (folded[:1],)) if folded else ()
                if first_variants:
                    marks = sql_placeholders(len(first_variants))
                    extra = conn.execute(f"""
                        SELECT u.id, u.username, u.display_name, u.rating, {_avatar_col}, u.active_banner, u.active_frame, u.active_name_effect,
                               CASE WHEN EXISTS (SELECT 1 FROM user_presence p WHERE CAST(p.username AS TEXT) = CAST(u.username AS TEXT) AND julianday(CAST(p.last_seen_at AS TEXT)) BETWEEN julianday('now', '-{PRESENCE_ONLINE_WINDOW_SECONDS} seconds') AND julianday('now', '+{PRESENCE_FUTURE_TOLERANCE_SECONDS} seconds')) AND NOT (u.presence_invisible IS NOT NULL AND LOWER(TRIM(CAST(u.presence_invisible AS TEXT))) NOT IN ('', '0', '0.0', 'false', 'nao', 'não', 'no')) THEN 1 ELSE 0 END AS online  -- Beta 124: EXISTS, gemea TEXT+BLOB nao duplica; Beta 149 (500#263): invisivel aparece offline (lixo nao-vazio = invisivel, fail-closed)
                        FROM users u
                        WHERE (LOWER(SUBSTR(u.username, 1, 1)) IN ({marks})
                               OR LOWER(SUBSTR(u.display_name, 1, 1)) IN ({marks}))
                          AND NOT EXISTS (SELECT 1 FROM user_blocks ub
                                          WHERE CAST(ub.blocker AS TEXT) = CAST(u.username AS TEXT)
                                            AND CAST(ub.blocked AS TEXT) = CAST(? AS TEXT))
                  AND ({_PUBLIC_VISIBLE_U})
                        ORDER BY (CAST(u.rating AS INTEGER) IS NULL) ASC, CAST(u.rating AS INTEGER) DESC LIMIT 300
                    """, (*first_variants, *first_variants, username)).fetchall()
                    seen = {row['id'] for row in rows}
                    for row in extra:
                        if len(rows) >= 10:
                            break
                        if row['id'] in seen:
                            continue
                        if (folded in _fold_accents(_as_text(row['username']))
                                or folded in _fold_accents(_as_text(row['display_name']))):
                            rows.append(row)
                            seen.add(row['id'])
        users = []
        _pending_avatar = []  # Beta 306: fase 2 so p/ quem faltou
        for _pos, row in enumerate(rows):
            _uname = _as_text(row['username'])  # Beta 94
            if known_hashes is None:
                _fields = _avatar_fields(row['avatar'], None, _uname)  # Beta 94/157 (300#149)
            else:
                _stored = _as_text(row['avatar_hash'])
                _fields, _needs_blob = _stored_avatar_fields(_stored, known_hashes, _uname)  # Beta 306
                if _needs_blob:
                    _pending_avatar.append((_pos, row['id'], _uname, _stored))
            users.append({
                "user_id": row['id'],
                "formatted_id": format_user_id(row['id']),
                "username": _uname,  # Beta 94
                "display_name": _as_text(row['display_name']) or _uname,  # Beta 94
                "rating": _safe_int(row['rating'], 400) or 400,  # Beta 86/296: rating podre (CAST=0) vira 400
                **_fields,  # Beta 94/157 (300#149); Beta 306: fase 2 preenche quem faltava
                # Beta 294: capa/moldura na busca, igual ao ranking.
                "active_banner": _as_text(row['active_banner']),
                "active_frame": _as_text(row['active_frame']),
                "active_name_effect": _as_text(
                    row['active_name_effect'])
                if _as_text(row['active_name_effect'])
                in NAME_EFFECT_ITEMS else "",  # Beta 358
                "online": bool(_safe_int(row['online'], 0))  # Beta 90
            })
        _fill_pending_avatars(conn, users, _pending_avatar, known_hashes)  # Beta 306

    return jsonify({"users": users})


# Ciclo 12 (payload/latencia): historico do perfil em UNION de dois
# ramos (brancas/pretas) em duas fases + estatisticas UNION, com os
# indices cobrindo games_profile_*_idx (core/db.py). Payload e
# ordem IDENTICOS aos de antes: grupo bom (data valida e <= agora
# +1d) antes do grupo ruim (futuro/invalido/NULL, Beta 124), dentro
# do grupo CAST(created_at AS TEXT) DESC, CAST(id AS TEXT) DESC.
# O CASE WHEN datetime() no ORDER BY antigo impedia indice de
# ordenacao (~145 ms PG a 20 mil partidas); a fase B so roda se a
# fase A nao enche a pagina, senao varreria o historico avaliando
# datetime() por linha atras de linha ruim que nao existe.
_PROFILE_HISTORY_STATUSES = (
    "('checkmate','stalemate','insufficient_material',"
    "'dead_position','seventy_five_moves','fivefold_repetition',"
    "'threefold_repetition','fifty_moves','draw_agreed','draw',"
    "'resigned','timeout','aborted','finished')")
_PROFILE_STATS_STATUSES = (
    "('checkmate','stalemate','insufficient_material',"
    "'dead_position','seventy_five_moves','fivefold_repetition',"
    "'threefold_repetition','fifty_moves','draw_agreed','draw',"
    "'resigned','timeout','finished')")
_PROFILE_GAME_COLUMNS = (
    "id, white_user, black_user, status, winner, "
    "termination_reason, created_at, game_type, time_initial, "
    "time_increment, rated, classic_mode")
PROFILE_HISTORY_PAGE = 25


def _profile_history_phase(conn, username, good, limit, offset=0):
    """Uma fase do historico: UNION ALL brancas/pretas (ramo das
    pretas com guarda p/ partida contra si contar 1x, como o OR
    antigo; white NULL entra pelo ramo das pretas), cada ramo com
    LIMIT proprio p/ o indice cobrindo parar cedo, ordem final no
    banco (collation igual a de antes)."""
    if good:
        phase = ("datetime(CAST(created_at AS TEXT)) IS NOT NULL "
                 "AND CAST(created_at AS TEXT) "
                 "<= datetime('now', '+1 day')")
    else:
        phase = ("(datetime(CAST(created_at AS TEXT)) IS NULL "
                 "OR CAST(created_at AS TEXT) "
                 "> datetime('now', '+1 day'))")
    branch = (
        f"SELECT {_PROFILE_GAME_COLUMNS} FROM games "
        f"WHERE CAST({{side}}_user AS TEXT) = ? "
        f"AND CAST(status AS TEXT) IN {_PROFILE_HISTORY_STATUSES} "
        f"AND {phase}{{guard}} "
        f"ORDER BY CAST(created_at AS TEXT) DESC, "
        f"CAST(id AS TEXT) DESC LIMIT ?")
    white = branch.format(side='white', guard='')
    black = branch.format(
        side='black',
        guard=(" AND (CAST(white_user AS TEXT) IS NULL "
               "OR CAST(white_user AS TEXT) <> ?)"))
    return conn.execute(
        f"SELECT {_PROFILE_GAME_COLUMNS} FROM ("
        f"SELECT {_PROFILE_GAME_COLUMNS} FROM ({white}) "
        f"UNION ALL "
        f"SELECT {_PROFILE_GAME_COLUMNS} FROM ({black})) AS phases "
        f"ORDER BY CAST(created_at AS TEXT) DESC, "
        f"CAST(id AS TEXT) DESC LIMIT ? OFFSET ?",
        (username, limit, username, username, limit,
         limit, offset)).fetchall()


def _profile_history(conn, username, offset):
    """Pagina do historico (25) na ordem de sempre, duas fases."""
    need = offset + PROFILE_HISTORY_PAGE
    good = _profile_history_phase(conn, username, True, need)
    if len(good) >= need:
        return good[offset:need]
    # Fase A esgotou (nenhum ramo bateu o teto): o resto da pagina
    # vem da fase B, pulando o que o offset ja consumiu dela.
    skip = max(0, offset - len(good))
    take = PROFILE_HISTORY_PAGE - max(0, len(good) - offset)
    bad = _profile_history_phase(
        conn, username, False, skip + take, offset=skip)
    return good[offset:] + bad[:take]


def _profile_stats(conn, username):
    """Estatisticas do perfil: UNION ALL dos dois lados sem
    status no WHERE (status vira filtro no CASE, index-only nos
    indices cobrindo). Self-game conta 1x (guarda no ramo das
    pretas); abortada fora, como antes."""
    branch = (
        "SELECT "
        f"SUM(CASE WHEN CAST(status AS TEXT) IN "
        f"{_PROFILE_STATS_STATUSES} THEN 1 ELSE 0 END) AS played, "
        f"SUM(CASE WHEN CAST(status AS TEXT) IN "
        f"{_PROFILE_STATS_STATUSES} "
        "AND CAST(winner AS TEXT) = ? THEN 1 ELSE 0 END) AS wins, "
        f"SUM(CASE WHEN CAST(status AS TEXT) IN "
        f"{_PROFILE_STATS_STATUSES} "
        "AND CAST(winner AS TEXT) = 'draw' THEN 1 ELSE 0 END) "
        "AS draws, "
        f"SUM(CASE WHEN CAST(status AS TEXT) IN "
        f"{_PROFILE_STATS_STATUSES} "
        "AND (CAST(winner AS TEXT) IS NULL "
        "OR CAST(winner AS TEXT) NOT IN ('white', 'black', 'draw')) "
        "THEN 1 ELSE 0 END) AS unknown "
        "FROM games WHERE CAST({side}_user AS TEXT) = ?{guard}")
    white = branch.format(side='white', guard='')
    black = branch.format(
        side='black',
        guard=(" AND (CAST(white_user AS TEXT) IS NULL "
               "OR CAST(white_user AS TEXT) <> ?)"))
    # CAST AS INTEGER: SUM no Postgres devolve numeric (Decimal
    # vira string no JSON); o payload de sempre e inteiro.
    return conn.execute(
        "SELECT CAST(COALESCE(SUM(played), 0) AS INTEGER) AS played, "
        "CAST(COALESCE(SUM(wins), 0) AS INTEGER) AS wins, "
        "CAST(COALESCE(SUM(draws), 0) AS INTEGER) AS draws, "
        "CAST(COALESCE(SUM(unknown), 0) AS INTEGER) AS unknown FROM ("
        f"{white} UNION ALL {black}) AS sides",
        ('white', username, 'black', username, username)).fetchone()

@social_bp.route('/players/<username>', methods=['GET'])
@rate_limit(max_requests=60, window_seconds=60)
def player_profile(username):
    """Perfil de um jogador (rating, bio, historico recente, relacao de amizade). Acesso:
    logado (a guarda global recusa anonimo).
    """
    viewer = session.get('username') or ''
    # Ciclo 12 (payload): modos opt-in aditivos — sem o parametro,
    # payload identico ao de sempre. history_only=1 devolve so
    # {success, history} ("mostrar mais" nao paga estatisticas/
    # amizade/online/vitrine/avatar); fields=display_name devolve
    # so {success, username, display_name} (desafio direto so troca
    # o rotulo). Mesma guarda e mesmo 404 do perfil cheio; valor
    # diferente do exato e ignorado (perfil cheio, compat).
    _history_only = request.args.get('history_only') == '1'
    _name_only = request.args.get('fields') == 'display_name'
    # Ciclo 13 (payload): fields=modal opt-in (perfil cheio ou
    # combinado com history_only): sem player_color/
    # termination_reason/stats.unknown (tela nao le) e vitrine
    # LIMIT 4 no SQL (tela ja corta em 4). Sem o parametro ou
    # com valor invalido, payload de sempre.
    _modal = request.args.get('fields') == 'modal'
    _light = _history_only or _name_only
    with get_db() as conn:
        # Beta 131: caixa/acento diferente resolve p/ a conta real,
        # como no resto do social (500#259); 'self' tambem casa.
        username = _canonical_username(conn, username)
        # Beta 306: opt-in (mapa ou ?avatar_hash= unico) decidido antes
        # da consulta p/ ler so o hash gravado quando o cliente ja tem
        # a foto (padrao da Beta 305); sem opt-in, o blob como antes.
        known_hashes = None if _light else _known_avatar_hashes()
        if not _light and 'avatar_hash' in request.args:
            known_hashes = dict(known_hashes or {})
            known_hashes[username] = request.args.get('avatar_hash') or ''
        _avatar_col = 'avatar' if known_hashes is None else 'avatar_hash AS avatar_hash'
        # Ciclo 13 (payload): online fundido na leitura do jogador
        # (EXISTS de presenca + presence_invisible na mesma SELECT;
        # EXISTS nao duplica linha com gemea, molde is_user_online:
        # invisivel = offline, janela com teto futuro).
        _online_col = (
            ", presence_invisible, CAST(EXISTS(SELECT 1 FROM "
            "user_presence WHERE CAST(username AS TEXT) = "
            "CAST(? AS TEXT) AND julianday(CAST(last_seen_at AS "
            f"TEXT)) BETWEEN julianday('now', "
            f"'-{PRESENCE_ONLINE_WINDOW_SECONDS} seconds') AND "
            f"julianday('now', "
            f"'+{PRESENCE_FUTURE_TOLERANCE_SECONDS} seconds')) "
            "AS INTEGER) AS _online_present")
        _player_cols = ('id, username, display_name, age_band, '
                        'account_kind, profile_visibility'
                        if _light else
                        f"id, username, display_name, bio, rating, "
                        f"{_avatar_col}, country_code, active_banner, "
                        f"active_frame, active_name_effect, inventory, "
                        f"util_status_text, util_title_text, "
                        f"util_profile_bg, age_band, account_kind, "
                        f"profile_visibility{_online_col}")
        player = conn.execute(
            # Beta 116 (S12): CAST casa username gravado em BLOB (era 404).
            f"SELECT {_player_cols} FROM users WHERE CAST(username AS TEXT) = ?",
            (username,) if _light else (username, username)
        ).fetchone()
        if not player:
            return jsonify({"error": "Jogador não encontrado."}), 404
        # Rodada 354/355: crianca nao tem perfil publico (404 p/
        # terceiro, sem confirmar existencia); adolescente com
        # perfil privado (padrao) so mostra o minimo p/ quem nao
        # e amigo aceito.
        _target_band = _as_text(player['age_band']) or 'unknown'
        _target_kind = _as_text(player['account_kind']) or 'standard'
        if viewer != username and (_target_kind == 'child'
                                   or _target_band == 'under_13'):
            return jsonify({"error": "Jogador não encontrado."}), 404
        if viewer != username and _target_band == '13_17' \
                and _as_text(player['profile_visibility']) != 'public':
            _is_friend = bool(viewer) and bool(conn.execute(
                "SELECT 1 FROM friend_requests WHERE "
                "CAST(status AS TEXT) = 'accepted' AND "
                "((CAST(sender AS TEXT) = ? AND "
                "CAST(recipient AS TEXT) = ?) OR "
                "(CAST(sender AS TEXT) = ? AND "
                "CAST(recipient AS TEXT) = ?)) LIMIT 1",
                (viewer, username, username, viewer)).fetchone())
            if not _is_friend:
                return jsonify({
                    "success": True,
                    "username": _as_text(player['username']),
                    "display_name": (
                        _as_text(player['display_name'])
                        or _as_text(player['username'])),
                    "private": True,
                    "history": [],
                })
        if _name_only:
            return jsonify({
                "success": True,
                "username": _as_text(player['username']),
                "display_name": (_as_text(player['display_name'])
                                 or _as_text(player['username'])),
            })
        if _light:
            avatar_fields = {}
        elif known_hashes is None:
            avatar_fields = _avatar_fields(player['avatar'], None, username)  # Beta 93/157 (300#149)
        else:
            _stored = _as_text(player['avatar_hash'])
            avatar_fields, _needs_blob = _stored_avatar_fields(_stored, known_hashes, username)  # Beta 306
            if _needs_blob:  # Beta 306: fase 2 — foto real + reparo unico do hash
                _one = [dict(avatar_fields)]
                _fill_pending_avatars(conn, _one, [(0, player['id'], username, _stored)], known_hashes)
                avatar_fields = _one[0]

        friend_status = 'none'
        if _light:
            pass
        elif viewer == username:
            friend_status = 'self'
        elif viewer:
            # Ciclo 13 (payload): amizade 3 consultas -> 1 (aceito
            # qualquer sentido > enviado pendente > recebido
            # pendente, mesma precedencia de antes; CAST idem).
            _fr_rows = conn.execute(
                "SELECT CAST(sender AS TEXT) AS sender, "
                "CAST(status AS TEXT) AS status FROM friend_requests "
                "WHERE (CAST(sender AS TEXT) = ? AND "
                "CAST(recipient AS TEXT) = ?) OR "
                "(CAST(sender AS TEXT) = ? AND "
                "CAST(recipient AS TEXT) = ?)",
                (viewer, username, username, viewer)).fetchall()
            if any(r['status'] == 'accepted' for r in _fr_rows):
                friend_status = 'friends'
            elif any(r['status'] == 'pending'
                     and r['sender'] == viewer for r in _fr_rows):
                friend_status = 'sent'
            elif any(r['status'] == 'pending'
                     and r['sender'] == username for r in _fr_rows):
                friend_status = 'received'

        # Histórico: só partidas encerradas; abortadas aparecem na
        # lista, mas não contam nas estatísticas. Ciclo 12: UNION
        # duas fases + estatisticas UNION (helpers acima), mesma
        # ordem/payload; history_only pula estatisticas e online.
        # Ciclo 13 (adversarial P3): offset alem do teto clamp no
        # teto (pagina vazia), nao volta a pagina 0 duplicando o
        # historico na tela; invalido segue 0 como sempre.
        # Ciclo 14: helper unico sem 500 em digito Unicode/gigante.
        _offset = _offset_clamped(request.args.get('offset'), 100000)
        games = _profile_history(conn, username, _offset)
        stats = None if _light else _profile_stats(conn, username)
        online = (False if _light else
                  not presence_invisible_value(
                      player['presence_invisible'])
                  and bool(_safe_int(player['_online_present'])))
        # Rodada 350: status so aparece com validade vigente;
        # titulo/fundo so com a posse no inventario.
        _util_status = (_as_text(player['util_status_text'])
                        if not _light and utility_active(
                            conn, username, 'util_status_30d') else '')
        _util_inv = _as_text(player['inventory']) if not _light else ''
        _util_title = (_as_text(player['util_title_text'])
                       if '"util_title_custom"' in _util_inv else '')
        _util_bg = (_as_text(player['util_profile_bg'])
                    if '"util_profile_bg"' in _util_inv
                    and _as_text(player['util_profile_bg'])
                    in PROFILE_BG_CHOICES else '')
        # Ciclo 13 (payload): vitrine na mesma conexao (antes um
        # segundo get_db); modal limita a 4 no SQL.
        showcase = [] if _light else [r[0] for r in conn.execute(
            "SELECT CAST(item_key AS TEXT) FROM user_showcase "
            "WHERE CAST(username AS TEXT) = ? ORDER BY position"
            + (" LIMIT 4" if _modal else ""),
            (username,)).fetchall()
            if r[0] not in ('seal:MD', 'seal:RF')]  # Beta 346
        # Beta 294: oponente do historico com nome/capa ATUAIS (antes
        # ia o username cru da partida e o nome velho sobrevivia).
        _opp_ids = player_identities(conn, [
            _as_text(g['black_user']) if _as_text(g['white_user']) == username
            else _as_text(g['white_user']) for g in games])

    history = []
    for game in games:
        # Beta 101: comparações decodificadas — white_user/winner em BLOB invertiam lado e resultado
        player_side = 'white' if _as_text(game['white_user']) == username else 'black'
        opponent = game['black_user'] if player_side == 'white' else game['white_user']
        if _as_text(game['status']) == 'aborted':
            result = 'aborted'
        elif not _as_text(game['winner']) or _as_text(game['winner']) not in ('white', 'black', 'draw'):
            # Beta 107 (300#65): partida encerrada sem vencedor registrado
            # (dado corrompido) não é aborto nem derrota — fica sem resultado.
            result = 'unknown'
        elif _as_text(game['winner']) == 'draw':
            result = 'draw'
        else:
            result = 'win' if _as_text(game['winner']) == player_side else 'loss'
        if _as_text(game['game_type']) == 'bot':
            kind = 'bot'
        else:
            _cm = game['classic_mode']
            _cm_text = _cm.decode('utf-8', 'replace') if isinstance(_cm, bytes) else (_cm if isinstance(_cm, str) else '')  # Beta 92: BLOB decodifica; '0' corrupto não é modo
            kind = 'ranked' if _safe_int(game['rated'], 0) else ('bermuda' if _cm_text not in ('', '0') else 'friendly')  # Beta 89: rated texto saneado
        _hist = {
            "game_id": game['id'],
            "opponent": _as_text(opponent) or 'Desconhecido',  # Beta 93
            "opponent_display_name": display_name_of(_opp_ids, opponent) or 'Desconhecido',  # Beta 294
            "opponent_banner": banner_of(_opp_ids, opponent),  # Beta 294
            "result": result,
            "status": _as_text(game['status']),  # Beta 93
            "termination_reason": _as_text(game['termination_reason']),  # Beta 93
            "played_at": _as_text(game['created_at']),  # Beta 93: BLOB derrubava o perfil
            "kind": kind,
            "time_initial": _safe_int(game['time_initial'], 180),  # Beta 89: tempo cru vazava texto
            "time_increment": _safe_int(game['time_increment'], 2),
            "player_color": player_side
        }
        if _modal:  # Ciclo 13: campos mortos do modal
            _hist.pop('termination_reason')
            _hist.pop('player_color')
        history.append(_hist)

    if _history_only:
        return jsonify({"success": True, "history": history})
    # Rodada 350: efeito de nome equipado (allowlist + posse, sem
    # expor inventario); name_effect booleano derivado p/ compat.
    _active_name = _as_text(player['active_name_effect'])
    if (_active_name not in NAME_EFFECT_ITEMS
            or f'"{_active_name}"' not in _as_text(player['inventory'])):
        _active_name = ''
    # Beta 157 (300#149): perfil aceita o mapa das listas e tambem o
    # ?avatar_hash= unico do /auth/me; sem nenhum dos dois, payload
    # identico ao de antes. Vitrine lida acima (Ciclo 13).
    return jsonify({
        "success": True,
        "user_id": player['id'],
        "formatted_id": format_user_id(player['id']),
        "username": _as_text(player['username']),  # Beta 93
        "display_name": _as_text(player['display_name']) or _as_text(player['username']),  # Beta 93
        "bio": _as_text(player['bio']),  # Beta 93: BLOB derrubava o perfil com 500
        "status_text": _util_status,
        "title_text": _util_title,
        "profile_bg": _util_bg,
        "rating": _safe_int(player['rating'], 400),  # Beta 86: rating saneado no payload
        "country_code": _as_text(player['country_code']),  # Beta 93
        **avatar_fields,  # Beta 93/157 (300#149); Beta 306: hash gravado/fase 2 resolvidos acima
        "active_banner": _as_text(player['active_banner']),  # Beta 93
        "active_frame": _as_text(player['active_frame']),  # Beta 93
        # Rodada 350: nome equipado no perfil publico (id do slot);
        # name_effect segue como booleano do brilho equipado.
        "active_name_effect": _active_name,
        "name_effect": _active_name == 'name_effect_penta',
        "aura": '"aura_penta"' in _as_text(player['inventory']),
        "online": online,
        "stats": {
            "played": stats['played'] or 0,
            "wins": stats['wins'] or 0,
            "draws": stats['draws'] or 0,
            # Beta 107 (300#65): sem vencedor válido; Ciclo 13:
            # modal nao le unknown (losses segue a mesma conta).
            **({} if _modal else
               {"unknown": stats['unknown'] or 0}),
            "losses": (stats['played'] or 0) - (stats['wins'] or 0) - (stats['draws'] or 0) - (stats['unknown'] or 0)
        },
        "friend_status": friend_status,
        "showcase": showcase,  # Beta 294: vitrine
        "history": history
    })

@social_bp.route('/presence/ping', methods=['POST'])
@rate_limit(max_requests=60, window_seconds=60)
def presence_ping():
    """Marca a propria presenca como online agora. Acesso: logado (so a propria conta)."""
    username = session.get('username')
    if not username:
        return jsonify({"error": "Não autenticado."}), 401
    with get_db() as conn:
        # Beta 119: presenca em BLOB nao casa a PK do upsert e nascia uma
        # segunda linha (ranking duplicava a pessoa). Remove a linha de
        # outro tipo da mesma conta antes de gravar a canonica.
        # Beta 136 (500#243): ping nao escreve se a presenca e nova
        # (<30s; cliente pinga a cada 45s, janela de frescor 120s).
        # Beta 309: o DELETE da gemea roda no maximo 1x/60 s por
        # conta/processo (1o ping limpa na hora); ping repetido dentro
        # da janela nao paga a escrita. A varredura global de 1 min em
        # cleanup_ephemeral_sessions (core/db.py) cobre o resto.
        _agora = time.time()
        if _agora - _last_presence_twin_cleanup.get(username, 0.0) > PRESENCE_TWIN_CLEANUP_INTERVAL_SECONDS:
            conn.execute("DELETE FROM user_presence WHERE CAST(username AS TEXT) = ? AND username <> CAST(username AS TEXT)", (username,))
            if len(_last_presence_twin_cleanup) > 4096:
                _last_presence_twin_cleanup.clear()
            _last_presence_twin_cleanup[username] = _agora
        conn.execute(f"""
            INSERT INTO user_presence (username, last_seen_at) VALUES (?, CURRENT_TIMESTAMP)
            ON CONFLICT(username) DO UPDATE SET last_seen_at = CURRENT_TIMESTAMP
            WHERE CAST(user_presence.last_seen_at AS TEXT) < datetime('now', '-{PRESENCE_PING_MIN_INTERVAL_SECONDS} seconds')
               OR CAST(user_presence.last_seen_at AS TEXT) > datetime('now', '+{PRESENCE_FUTURE_TOLERANCE_SECONDS} seconds')
        """, (username,))
        cleanup_ephemeral_sessions(conn, username)
    return jsonify({"success": True})

@social_bp.route('/challenges/direct', methods=['POST'])
@rate_limit(max_requests=15, window_seconds=60)
def send_direct_challenge():
    """Envia desafio direto a um amigo online. Acesso: logado com Google vinculado e amigo do
    destinatario; bloqueio, opt-out e presenca invisivel respondem como offline.
    """
    sender = session.get('username')
    data = _json_dict(request.get_json(silent=True))  # Beta 96: corpo nao-objeto nao e 500
    recipient = _text_field(data.get('recipient', '')).strip()
    time_control = _text_field(data.get('time_control', DEFAULT_TIME_CONTROL))
    if not sender:
        return jsonify({"error": "Não autenticado."}), 401
    if not recipient or recipient == sender:
        return jsonify({"error": "Desafio inválido."}), 400
    # Beta 138 (500#262, parcial): forma canonica gravada ('060,00'
    # vira '60,0').
    # Beta 289 (500#262, decisao registrada): SEM faixa de rating
    # forcada e sem lista fechada de ritmos no desafio direto. E
    # partida amistosa entre amigos (amizade exigida, rated=0 no
    # aceite): rating nao esta em jogo, o destinatario ve o ritmo
    # no convite e aceita/recusa livremente (com opt-out, bloqueio
    # e cooldown apos recusa). Forcar faixa impediria amigo forte
    # de jogar com amigo iniciante — o oposto do produto. O ritmo
    # ja e limitado pela forma canonica (10 s a 2 h, acrescimo ate
    # 60 s, igual ao personalizado do resto do jogo).
    time_control = canonical_time_control(time_control)
    if time_control is None:
        return jsonify({"error": "Controle de tempo inválido."}), 400

    with get_db() as conn:
        if _social_restricted(conn, sender):
            return _social_restricted_response()
        recipient = _canonical_username(conn, recipient)  # Beta 128 (500#259)
        if recipient == sender:
            return jsonify({"error": "Desafio inválido."}), 400
        _child_block = _child_recipient_response(conn, recipient)
        if _child_block:
            return _child_block
        # Beta 298: travas de escopo (remetente=teto de pendentes,
        # destinatario=opt-out/invisivel, par=bloqueio/amizade).
        begin_scoped_transaction(conn, f"direct-challenge-sender:{sender}")
        begin_scoped_transaction(conn, f"direct-challenge-recipient:{recipient}")
        _lock_social_pair(conn, sender, recipient)
        # Beta 147 (500#244/#265): desafio direto nao fura bloqueio;
        # bloqueado ve o mesmo erro de jogador offline.
        _block = block_between(conn, sender, recipient)
        if _block == 'in':
            return jsonify({"error": "Este jogador não está online."}), 404
        if _block == 'out':
            return jsonify({"error": "Desafio inválido."}), 400
        # Beta 298 (fluidez): opt-out, Google dos dois, existencia do
        # destinatario, amizade, pendente do par, cooldown e teto do
        # remetente numa consulta so (antes 7 idas ao banco; em
        # producao cada uma e um round-trip Render<->Neon). A ORDEM
        # das respostas e a mesma de antes: bloqueio/opt-out com o
        # 404 indistinto (sem oraculo), Google do remetente, conta
        # inexistente, amizade, Google do destinatario, pendente,
        # cooldown, teto. Invisivel/offline RECEBE convite
        # persistente de 30 min: presenca nao e portao do envio.
        checks = conn.execute(f"""
            SELECT
              (SELECT direct_challenges_opt_out FROM users
                WHERE CAST(username AS TEXT) = CAST(? AS TEXT)) AS opt_out,
              (SELECT google_sub FROM users
                WHERE CAST(username AS TEXT) = CAST(? AS TEXT)) AS sender_google,
              (SELECT google_sub FROM users
                WHERE CAST(username AS TEXT) = CAST(? AS TEXT)) AS recipient_google,
              EXISTS(SELECT 1 FROM users
                WHERE CAST(username AS TEXT) = CAST(? AS TEXT)) AS recipient_exists,
              EXISTS(SELECT 1 FROM friend_requests
                WHERE CAST(status AS TEXT) = 'accepted' AND (
                  (CAST(sender AS TEXT) = CAST(? AS TEXT) AND CAST(recipient AS TEXT) = CAST(? AS TEXT))
                  OR (CAST(sender AS TEXT) = CAST(? AS TEXT) AND CAST(recipient AS TEXT) = CAST(? AS TEXT))
                )) AS friends,
              EXISTS(SELECT 1 FROM direct_challenges
                WHERE CAST(sender AS TEXT) = CAST(? AS TEXT) AND CAST(recipient AS TEXT) = CAST(? AS TEXT)
                  AND CAST(status AS TEXT) = 'pending'
                  AND CAST(created_at AS TEXT) BETWEEN datetime('now', '-{DIRECT_CHALLENGE_TTL_MINUTES} minutes') AND datetime('now', '+{DIRECT_CHALLENGE_FUTURE_TOLERANCE_SECONDS} seconds')) AS pair_pending,
              EXISTS(SELECT 1 FROM direct_challenges
                WHERE CAST(sender AS TEXT) = CAST(? AS TEXT) AND CAST(recipient AS TEXT) = CAST(? AS TEXT)
                  AND CAST(status AS TEXT) = 'declined'
                  AND CAST(responded_at AS TEXT) BETWEEN datetime('now', '-{DIRECT_CHALLENGE_DECLINE_COOLDOWN_MINUTES} minutes') AND datetime('now', '+{DIRECT_CHALLENGE_DECLINE_FUTURE_TOLERANCE_MINUTES} minutes')) AS pair_declined,
              (SELECT COUNT(*) FROM direct_challenges
                WHERE CAST(sender AS TEXT) = CAST(? AS TEXT) AND CAST(status AS TEXT) = 'pending'
                  AND CAST(created_at AS TEXT) BETWEEN datetime('now', '-{DIRECT_CHALLENGE_TTL_MINUTES} minutes') AND datetime('now', '+{DIRECT_CHALLENGE_FUTURE_TOLERANCE_SECONDS} seconds')) AS sender_pending
        """, (recipient, sender, recipient, recipient,
              sender, recipient, recipient, sender,
              sender, recipient, sender, recipient, sender)).fetchone()
        if direct_challenges_opted_out_value(checks['opt_out']):
            return jsonify({"error": "Este jogador não está online."}), 404
        if not google_sub_sane(checks['sender_google']):
            return jsonify({"error": "Para jogar online, conecte uma conta Google ao seu perfil."}), 403
        if not checks['recipient_exists']:
            return jsonify({"error": "Este jogador não está online."}), 404
        # Beta 159: desafio direto exige amizade confirmada.
        if not checks['friends']:
            return jsonify({"error": "Desafio direto é só entre amigos. Adicione este jogador como amigo para desafiar."}), 403
        # Beta 298: Google do destinatario conferido no ENVIO (antes
        # o convite chegava e o aceite dava 403 sem o remetente saber).
        if not google_sub_sane(checks['recipient_google']):
            return jsonify({"error": "Este amigo ainda não vinculou uma conta Google, necessária para jogar online."}), 403
        if checks['pair_pending']:
            return jsonify({"error": "Já existe um convite pendente para este jogador."}), 409
        if checks['pair_declined']:
            return jsonify({"error": "Muitas requisições em curto intervalo. Aguarde alguns instantes."}), 429
        if _safe_int(checks['sender_pending'], 0) >= DIRECT_CHALLENGE_MAX_PENDING_PER_SENDER:
            return jsonify({"error": f"Você já tem {DIRECT_CHALLENGE_MAX_PENDING_PER_SENDER} convites pendentes. Aguarde a resposta."}), 429
        challenge = conn.execute(
            "INSERT INTO direct_challenges (sender, recipient, time_control) VALUES (?, ?, ?)",
            (sender, recipient, time_control)
        )
        challenge_id = challenge.lastrowid

    return jsonify({"success": True, "challenge_id": challenge_id, "message": "Convite enviado."})

@social_bp.route('/challenges/direct', methods=['GET'])
@rate_limit(max_requests=120, window_seconds=60)
def list_direct_challenges():
    """Desafios diretos pendentes recebidos e enviados. Acesso: logado (so os proprios)."""
    global _last_direct_challenge_sweep
    username = session.get('username')
    if not username:
        return jsonify({"error": "Não autenticado."}), 401
    with get_db() as conn:
        # Beta 70 (bug de fluidez): esta consulta roda a cada 8 s no cliente
        # e fazia um UPDATE global de expiração em TODA chamada — escrita
        # serializada por poll de cada pessoa online, sem rate limit nenhum
        # (130 chamadas seguidas respondiam 200, reproduzido). Agora a
        # varredura roda no máximo 1x por minuto no processo (mesmo padrão
        # da Beta 47 no /notifications) e a lista de entrada filtra os
        # expirados de 2 minutos direto no SELECT — a mesma janela que o
        # /respond já usava — então nada vencido aparece entre varreduras.
        if time.time() - _last_direct_challenge_sweep > EXPIRY_SWEEP_INTERVAL_SECONDS:
            _last_direct_challenge_sweep = time.time()
            conn.execute(f"""
                UPDATE direct_challenges SET status = 'expired', responded_at = CURRENT_TIMESTAMP
                WHERE CAST(status AS TEXT) = 'pending' AND (CAST(created_at AS TEXT) < datetime('now', '-{DIRECT_CHALLENGE_TTL_MINUTES} minutes')
                      OR CAST(created_at AS TEXT) > datetime('now', '+{DIRECT_CHALLENGE_FUTURE_TOLERANCE_SECONDS} seconds'))  -- Beta 119/121: BLOB e futuro expiram
            """)
        # Beta 310 (latencia): entrada e saida fundidas em 1 SELECT com
        # UNION ALL (padrao das Betas 303/304) — o poll roda a cada 8 s
        # para TODA conta logada e fazia 2 SELECTs sequenciais por
        # chamada (em producao, cada um e um round-trip Render<->Neon).
        # Cada ramo mantem o proprio JOIN, janela e LIMIT de antes; a
        # coluna kind separa as listas na volta e o ORDER BY externo
        # (kind, id DESC) preserva a ordem de cada lista. Colunas que
        # so um ramo usa voltam NULL no outro e o payload abaixo ignora
        # as do ramo alheio — formato identico ao anterior.
        # Ciclo 8 (varredura P0 Postgres): NULL sem tipo em subquery
        # resolve p/ text no PG; user_id (int no outro ramo) e os
        # textos ganham CAST explicito, igual ao Bermuda.
        fused_rows = conn.execute(f"""
            SELECT kind, id, other_user, display_name, banner, time_control, status, game_id, user_id FROM (
                SELECT 0 AS kind, c.id AS id, CAST(c.sender AS TEXT) AS other_user,
                       u.display_name AS display_name, u.active_banner AS banner,
                       c.time_control AS time_control,
                       CAST(NULL AS TEXT) AS status,
                       CAST(NULL AS TEXT) AS game_id,
                       u.id AS user_id
                FROM direct_challenges c JOIN users u ON CAST(u.username AS TEXT) = CAST(c.sender AS TEXT)
                WHERE CAST(c.recipient AS TEXT) = ? AND CAST(c.status AS TEXT) = 'pending'  -- Beta 116 (S12): status BLOB era invisível
                  AND CAST(c.created_at AS TEXT) BETWEEN datetime('now', '-{DIRECT_CHALLENGE_TTL_MINUTES} minutes') AND datetime('now', '+{DIRECT_CHALLENGE_FUTURE_TOLERANCE_SECONDS} seconds')  -- Beta 119/121
                ORDER BY c.id DESC LIMIT {DIRECT_CHALLENGE_INCOMING_LIMIT}  -- Beta 117 (500#246): novos primeiro
            ) UNION ALL SELECT kind, id, other_user, display_name, banner, time_control, status, game_id, user_id FROM (
                SELECT 1 AS kind, c.id AS id, CAST(c.recipient AS TEXT) AS other_user,
                       u.display_name AS display_name, u.active_banner AS banner,
                       CAST(NULL AS TEXT) AS time_control,
                       c.status AS status, c.game_id AS game_id,
                       CAST(NULL AS BIGINT) AS user_id
                FROM direct_challenges c
                LEFT JOIN users u ON CAST(u.username AS TEXT) = CAST(c.recipient AS TEXT)
                WHERE CAST(c.sender AS TEXT) = ? AND CAST(c.created_at AS TEXT) BETWEEN datetime('now', '-{DIRECT_CHALLENGE_OUTGOING_HISTORY_DAYS} day') AND datetime('now', '+{DIRECT_CHALLENGE_FUTURE_TOLERANCE_SECONDS} seconds')  -- Beta 121
                ORDER BY c.id DESC LIMIT {DIRECT_CHALLENGE_OUTGOING_LIMIT}
            ) ORDER BY kind ASC, id DESC
        """, (username, username)).fetchall()
    incoming = [{
        "id": row['id'], "sender": _as_text(row['other_user']),  # Beta 94
        "display_name": _as_text(row['display_name']) or _as_text(row['other_user']),  # Beta 94
        "active_banner": _as_text(row['banner']),  # Beta 294
        "time_control": _as_text(row['time_control']),  # Beta 94
        "formatted_id": format_user_id(row['user_id'])
    } for row in fused_rows if _safe_int(row['kind'], 0) == 0]
    outgoing = [{
        "id": row['id'], "recipient": _as_text(row['other_user']),  # Beta 94
        # Beta 294: destinatario com nome/capa atuais.
        "recipient_display_name": _as_text(row['display_name']) or _as_text(row['other_user']),
        "recipient_banner": _as_text(row['banner']),
        "status": _as_text(row['status']), "game_id": _as_text(row['game_id'])  # Beta 94
    } for row in fused_rows if _safe_int(row['kind'], 0) == 1]
    return jsonify({"incoming": incoming, "outgoing": outgoing})

@social_bp.route('/challenges/direct/respond', methods=['POST'])
@rate_limit(max_requests=15, window_seconds=60)
def respond_direct_challenge():
    """Aceita ou recusa desafio direto pendente e cria a partida ao aceitar. Acesso: logado
    destinatario, amigo do remetente, com Google vinculado dos dois lados.
    """
    recipient = session.get('username')
    data = _json_dict(request.get_json(silent=True))  # Beta 96: corpo nao-objeto nao e 500
    challenge_id = parse_bounded_integer(data.get('challenge_id'), 1, 2_147_483_647)
    accept = data.get('accept')
    if not isinstance(accept, bool):  # Beta 95: 'true'/1/ausente não vira recusa destrutiva
        return jsonify({"error": "Resposta inválida."}), 400
    if not recipient:
        return jsonify({"error": "Não autenticado."}), 401
    if challenge_id is None:
        return jsonify({"error": "Convite inválido."}), 400

    with get_db() as conn:
        begin_scoped_transaction(conn, f"direct-challenge:{challenge_id}")  # Beta 298
        challenge = conn.execute(f"""
            SELECT sender, recipient, time_control FROM direct_challenges
            WHERE id = ? AND CAST(recipient AS TEXT) = ? AND CAST(status AS TEXT) = 'pending'
              AND CAST(created_at AS TEXT) BETWEEN datetime('now', '-{DIRECT_CHALLENGE_TTL_MINUTES} minutes') AND datetime('now', '+{DIRECT_CHALLENGE_FUTURE_TOLERANCE_SECONDS} seconds')  -- Beta 119/121: futuro = expirado
        """, (challenge_id, recipient)).fetchone()
        if not challenge:
            return jsonify({"error": "Convite não encontrado ou já respondido."}), 404

        game_id = None
        if accept:
            # Beta 159 (500#244): amizade tambem no aceite — convite
            # legado (antes da regra) ou amizade desfeita depois do
            # envio nao vira partida. Recusar segue livre sempre.
            if not are_friends(conn, recipient, _as_text(challenge['sender'])):
                return jsonify({"error": "Desafio direto é só entre amigos. Adicione este jogador como amigo para desafiar."}), 403
            if not google_account_is_linked(conn, recipient) or not google_account_is_linked(conn, challenge['sender']):
                return jsonify({"error": "Para jogar online, os dois jogadores precisam vincular uma conta Google."}), 403
            # Beta 68: trava comum do par antes da conferência de partida
            # ativa — a mesma que fila/join/clube/revanche tomam.
            lock_user_games_pair(conn, recipient, challenge['sender'])
            active = conn.execute(
                "SELECT 1 FROM games WHERE CAST(status AS TEXT) = 'active' AND (CAST(white_user AS TEXT) IN (?, ?) OR CAST(black_user AS TEXT) IN (?, ?)) LIMIT 1",
                (recipient, challenge['sender'], recipient, challenge['sender'])
            ).fetchone()
            if active:
                return jsonify({"error": "Um dos jogadores já está em uma partida ativa."}), 409
            # Beta 83: ritmo gravado corrompido (ex.: inteiro gigante) fazia
            # float(initial_time) estourar OverflowError no INSERT (500) —
            # parse_time_control valida a faixa (10–7200/0–60) antes, como o
            # caminho de clube; fora da faixa cai no ritmo padrão.
            parsed_tc = parse_time_control(challenge['time_control']) if isinstance(challenge['time_control'], str) else None
            initial_time, increment = parsed_tc if parsed_tc is not None else (180, 2)
            game_id = secrets.token_urlsafe(8)
            white_user, black_user = ((challenge['sender'], recipient) if random.random() < 0.5
                                      else (recipient, challenge['sender']))
            # Beta 166 (300#41/#95): INSERT unico (core/db.insert_game).
            insert_game(conn, game_id=game_id, white_user=white_user,
                        black_user=black_user,
                        creator_user=challenge['sender'],
                        creator_color='random', game_type='pvp',
                        time_initial=initial_time, time_increment=increment,
                        white_time=float(initial_time),
                        black_time=float(initial_time),
                        last_move_time=time.time(), status='active', rated=0)
        status = 'accepted' if accept else 'declined'
        # Beta 59: mesmo padrão do aceite de desafio de clube — o UPDATE só
        # vale sobre o convite ainda pendente, com rowcount conferido; se
        # outro caminho já respondeu, a partida criada volta atrás (rollback)
        # em vez de ficar órfã com o game_id sobrescrito.
        claimed_challenge = conn.execute(
            "UPDATE direct_challenges SET status = ?, game_id = ?, responded_at = CURRENT_TIMESTAMP WHERE id = ? AND CAST(status AS TEXT) = 'pending'",
            (status, game_id, challenge_id)
        )
        if claimed_challenge.rowcount != 1:
            conn.rollback()
            return jsonify({"error": "Convite não encontrado ou já respondido."}), 409
    return jsonify({"success": True, "status": status, "game_id": game_id})

@social_bp.route('/notifications', methods=['GET'])
@rate_limit(max_requests=SOCIAL_READ_RATE_LIMIT, window_seconds=SOCIAL_RATE_WINDOW_SECONDS)
def notifications():
    """Caixa de avisos: pedidos de amizade, presentes, revanche e desafios de clube. Acesso: logado
    (so os proprios).
    """
    global _last_notification_sweep
    username = session.get('username')
    if not username:
        return jsonify({"error": "Não autenticado."}), 401

    with get_db() as conn:
        # Beta 47: a varredura de expirados abria BEGIN IMMEDIATE e fazia
        # UPDATEs em toda consulta (o cliente busca a cada ~60 s). Agora ela
        # roda no máximo 1× por minuto no processo, como a limpeza da fila:
        # o atraso é irrelevante perto da expiração de 7 dias e os polls
        # viram só leitura, sem serializar escrita no SQLite.
        if time.time() - _last_notification_sweep > EXPIRY_SWEEP_INTERVAL_SECONDS:
            _last_notification_sweep = time.time()
            conn.execute("BEGIN IMMEDIATE")
            # Beta 106 (300#69): a varredura era filtrada pelo usuário atual
            # (sender/recipient = quem consultou) — presente/rematch vencido
            # de outro jogador nunca expirava enquanto ele não abria as
            # notificações, e o estorno ficava travado até 7 dias depois do
            # vencimento. A expiração é global (o throttle de 60 s segue) e
            # o estorno continua guardado por rowcount (Beta 59).
            expired_gifts = conn.execute(f"""
                SELECT id, sender, item_id, item_price, fee FROM gift_requests
                WHERE CAST(status AS TEXT) = 'pending' AND (created_at < datetime('now', '-{GIFT_TTL_DAYS} days') OR CAST(created_at AS TEXT) > datetime('now', '+{GIFT_FUTURE_TOLERANCE_DAYS} day') OR datetime(CAST(created_at AS TEXT)) IS NULL)  -- Beta 115: expiracao fail-closed
            """).fetchall()
            for gift in expired_gifts:
                # Beta 59: o estorno só sai quando o UPDATE reivindicou o
                # presente (rowcount=1). Sem a conferência, um presente já
                # aceito/recusado por outro caminho seria estornado de novo.
                claimed_gift = conn.execute(
                    "UPDATE gift_requests SET status = 'expired', responded_at = CURRENT_TIMESTAMP WHERE id = ? AND CAST(status AS TEXT) = 'pending'",
                    (gift['id'],)
                )
                if claimed_gift.rowcount == 1:
                    _refund_gift_to_sender(conn, gift)
            conn.execute("""
                UPDATE rematch_requests SET status = 'expired'
                WHERE CAST(status AS TEXT) = 'pending' AND (created_at < datetime('now', '-7 days') OR CAST(created_at AS TEXT) > datetime('now', '+1 day') OR datetime(CAST(created_at AS TEXT)) IS NULL)  -- Beta 124: futuro/ilegivel expira, como presente
            """)  # Beta 106 (300#69): expiração global, como os presentes acima
        # Beta 304 (latencia): as 7 listas da caixa (amizade,
        # revanche, updates de revanche, jogo de clube, desafio
        # aberto de clube, direto e presentes) eram 7 SELECTs por
        # chamada — o cliente consulta a cada ~60 s e, em producao,
        # cada SELECT e um round-trip Render<->Neon. Agora e 1
        # UNION ALL com rotulo por ramo ('kind'), os MESMOS filtros,
        # tetos e ordens de antes: cada ramo e uma subquery
        # subquery com LIMIT por ramo porque LIMIT por ramo
        # so vale assim no SQLite e no PostgreSQL (sem subquery o
        # LIMIT cai no composto inteiro); o ROW_NUMBER() do ramo
        # guarda a ordem original e o ORDER BY externo (kind, rn)
        # devolve cada lista na mesma sequencia. Colunas fora do
        # ramo sao NULL com CAST explicito (TEXT/INTEGER) para o
        # UNION casar tipos nos dois bancos. A varredura de
        # expirados acima segue intacta (throttle de 60 s).
        # Ciclo 4: presente da Administracao vira o 8o ramo do
        # UNION (era SELECT separada fora da fusao da Beta 304:
        # poll de 12 s pagava +1 round-trip). Colunas reusadas com
        # o mesmo significado do payload: status=gift_type,
        # item_price=amount, creator=sent_by, created_at=expires_at;
        # filtro/teto/ordem identicos aos da SELECT antiga.
        _admin_gift_now = datetime.datetime.now(
            datetime.timezone.utc).strftime('%Y-%m-%d %H:%M:%S')
        _inbox_rows = conn.execute(f"""
            SELECT kind, rn, id, club_id, game_id, sender, display_name, created_at, status, club_name, creator, creator_display, creator_banner, time_control, mode, active_banner, item_id, message, item_price, fee FROM (
                SELECT kind, rn, id, club_id, game_id, sender, display_name, created_at, status, club_name, creator, creator_display, creator_banner, time_control, mode, active_banner, item_id, message, item_price, fee FROM (
                    SELECT 'friend' AS kind,
                           ROW_NUMBER() OVER (ORDER BY CAST(fr.created_at AS TEXT) DESC, fr.sender DESC) AS rn,
                           CAST(NULL AS INTEGER) AS id, CAST(NULL AS INTEGER) AS club_id, CAST(NULL AS TEXT) AS game_id,
                           CAST(fr.sender AS TEXT) AS sender, CAST(u.display_name AS TEXT) AS display_name,
                           CAST(fr.created_at AS TEXT) AS created_at, CAST(NULL AS TEXT) AS status,
                           CAST(NULL AS TEXT) AS club_name, CAST(NULL AS TEXT) AS creator,
                           CAST(NULL AS TEXT) AS creator_display, CAST(NULL AS TEXT) AS creator_banner,
                           CAST(NULL AS TEXT) AS time_control, CAST(NULL AS TEXT) AS mode,
                           CAST(NULL AS TEXT) AS active_banner, CAST(NULL AS TEXT) AS item_id,
                           CAST(NULL AS TEXT) AS message, CAST(NULL AS INTEGER) AS item_price,
                           CAST(NULL AS INTEGER) AS fee
                    FROM friend_requests fr JOIN users u ON CAST(u.username AS TEXT) = CAST(fr.sender AS TEXT)
                    WHERE CAST(fr.recipient AS TEXT) = ? AND CAST(fr.status AS TEXT) = 'pending'  -- Beta 116 (S12): status BLOB era invisivel
                      AND CAST(fr.created_at AS TEXT) BETWEEN datetime('now', '-{FRIEND_REQUEST_TTL_DAYS} days') AND datetime('now', '+{FRIEND_REQUEST_FUTURE_TOLERANCE_DAYS} day')  -- Beta 121: expirado (30 d) nao ocupa a caixa
                    LIMIT {FRIEND_INBOX_LIMIT}
                )
                UNION ALL
                SELECT kind, rn, id, club_id, game_id, sender, display_name, created_at, status, club_name, creator, creator_display, creator_banner, time_control, mode, active_banner, item_id, message, item_price, fee FROM (
                    SELECT 'rematch' AS kind,
                           ROW_NUMBER() OVER (ORDER BY CAST(rr.created_at AS TEXT) DESC, rr.id DESC) AS rn,
                           CAST(rr.id AS INTEGER) AS id, CAST(NULL AS INTEGER) AS club_id, CAST(NULL AS TEXT) AS game_id,
                           CAST(rr.requester AS TEXT) AS sender, CAST(u.display_name AS TEXT) AS display_name,
                           CAST(rr.created_at AS TEXT) AS created_at, CAST(NULL AS TEXT) AS status,
                           CAST(NULL AS TEXT) AS club_name, CAST(NULL AS TEXT) AS creator,
                           CAST(NULL AS TEXT) AS creator_display, CAST(NULL AS TEXT) AS creator_banner,
                           CAST(NULL AS TEXT) AS time_control, CAST(NULL AS TEXT) AS mode,
                           CAST(NULL AS TEXT) AS active_banner, CAST(NULL AS TEXT) AS item_id,
                           CAST(NULL AS TEXT) AS message, CAST(NULL AS INTEGER) AS item_price,
                           CAST(NULL AS INTEGER) AS fee
                    FROM rematch_requests rr
                    JOIN users u ON CAST(u.username AS TEXT) = CAST(rr.requester AS TEXT)
                    WHERE CAST(rr.opponent AS TEXT) = ? AND CAST(rr.status AS TEXT) = 'pending'  -- Beta 116 (S12): idem
                      AND CAST(rr.created_at AS TEXT) BETWEEN datetime('now', '-7 days') AND datetime('now', '+1 day')  -- Beta 124: futuro nao esconde legitimo no LIMIT
                      AND NOT EXISTS (SELECT 1 FROM user_blocks ub
                                      WHERE CAST(ub.blocker AS TEXT) = CAST(? AS TEXT)
                                        AND CAST(ub.blocked AS TEXT) = CAST(rr.requester AS TEXT))  -- Ciclo 14: revanche de quem o destinatario bloqueou some (legado anterior ao bloqueio idem; molde do presente)
                    LIMIT 50
                )
                UNION ALL
                SELECT kind, rn, id, club_id, game_id, sender, display_name, created_at, status, club_name, creator, creator_display, creator_banner, time_control, mode, active_banner, item_id, message, item_price, fee FROM (
                    SELECT 'rematch_update' AS kind,
                           ROW_NUMBER() OVER (ORDER BY CAST(rr.responded_at AS TEXT) DESC, rr.id DESC) AS rn,
                           CAST(rr.id AS INTEGER) AS id, CAST(NULL AS INTEGER) AS club_id, CAST(rr.new_game_id AS TEXT) AS game_id,
                           CAST(NULL AS TEXT) AS sender, CAST(NULL AS TEXT) AS display_name,
                           CAST(NULL AS TEXT) AS created_at, CAST(rr.status AS TEXT) AS status,
                           CAST(NULL AS TEXT) AS club_name, CAST(NULL AS TEXT) AS creator,
                           CAST(NULL AS TEXT) AS creator_display, CAST(NULL AS TEXT) AS creator_banner,
                           CAST(NULL AS TEXT) AS time_control, CAST(NULL AS TEXT) AS mode,
                           CAST(NULL AS TEXT) AS active_banner, CAST(NULL AS TEXT) AS item_id,
                           CAST(NULL AS TEXT) AS message, CAST(NULL AS INTEGER) AS item_price,
                           CAST(NULL AS INTEGER) AS fee
                    FROM rematch_requests rr
                    WHERE CAST(rr.requester AS TEXT) = ? AND CAST(rr.status AS TEXT) IN ('accepted', 'declined')
                      AND CAST(rr.responded_at AS TEXT) BETWEEN datetime('now', '-1 day') AND datetime('now', '+1 day')  -- Beta 124: teto futuro idem
                      AND NOT EXISTS (SELECT 1 FROM user_blocks ub
                                      WHERE CAST(ub.blocker AS TEXT) = CAST(? AS TEXT)
                                        AND CAST(ub.blocked AS TEXT) = CAST(rr.opponent AS TEXT))  -- Ciclo 14: update de revanche c/ quem o solicitante bloqueou some (inclusive o declined que o proprio bloqueio gerou)
                    LIMIT 50
                )
                UNION ALL
                SELECT kind, rn, id, club_id, game_id, sender, display_name, created_at, status, club_name, creator, creator_display, creator_banner, time_control, mode, active_banner, item_id, message, item_price, fee FROM (
                    SELECT 'club_game' AS kind,
                           ROW_NUMBER() OVER (ORDER BY cc.id DESC) AS rn,
                           CAST(NULL AS INTEGER) AS id, CAST(cc.club_id AS INTEGER) AS club_id, CAST(cc.game_id AS TEXT) AS game_id,
                           CAST(NULL AS TEXT) AS sender, CAST(NULL AS TEXT) AS display_name,
                           CAST(NULL AS TEXT) AS created_at, CAST(NULL AS TEXT) AS status,
                           CAST(NULL AS TEXT) AS club_name, CAST(NULL AS TEXT) AS creator,
                           CAST(NULL AS TEXT) AS creator_display, CAST(NULL AS TEXT) AS creator_banner,
                           CAST(NULL AS TEXT) AS time_control, CAST(NULL AS TEXT) AS mode,
                           CAST(NULL AS TEXT) AS active_banner, CAST(NULL AS TEXT) AS item_id,
                           CAST(NULL AS TEXT) AS message, CAST(NULL AS INTEGER) AS item_price,
                           CAST(NULL AS INTEGER) AS fee
                    FROM club_challenges cc JOIN games g ON g.id = cc.game_id
                    WHERE CAST(cc.creator AS TEXT) = CAST(? AS TEXT) AND CAST(cc.status AS TEXT) = 'accepted' AND CAST(g.status AS TEXT) = 'active'
                    LIMIT 5
                )
                UNION ALL
                SELECT kind, rn, id, club_id, game_id, sender, display_name, created_at, status, club_name, creator, creator_display, creator_banner, time_control, mode, active_banner, item_id, message, item_price, fee FROM (
                    SELECT 'club_challenge' AS kind,
                           ROW_NUMBER() OVER (ORDER BY cc.id DESC) AS rn,
                           CAST(cc.id AS INTEGER) AS id, CAST(cc.club_id AS INTEGER) AS club_id, CAST(NULL AS TEXT) AS game_id,
                           CAST(NULL AS TEXT) AS sender, CAST(NULL AS TEXT) AS display_name,
                           CAST(cc.created_at AS TEXT) AS created_at, CAST(NULL AS TEXT) AS status,
                           CAST(c.name AS TEXT) AS club_name, CAST(cc.creator AS TEXT) AS creator,
                           CAST(cu.display_name AS TEXT) AS creator_display, CAST(cu.active_banner AS TEXT) AS creator_banner,
                           CAST(cc.time_control AS TEXT) AS time_control, CAST(cc.mode AS TEXT) AS mode,
                           CAST(NULL AS TEXT) AS active_banner, CAST(NULL AS TEXT) AS item_id,
                           CAST(NULL AS TEXT) AS message, CAST(NULL AS INTEGER) AS item_price,
                           CAST(NULL AS INTEGER) AS fee
                    FROM club_challenges cc
                    JOIN clubs c ON c.id = cc.club_id
                    LEFT JOIN users cu ON CAST(cu.username AS TEXT) = CAST(cc.creator AS TEXT)
                    WHERE CAST(cc.status AS TEXT) = 'open'
                      AND CAST(cc.creator AS TEXT) != CAST(? AS TEXT)
                      AND CAST(cc.created_at AS TEXT) BETWEEN datetime('now', '-1 day') AND datetime('now', '+1 day')
                      AND EXISTS (SELECT 1 FROM club_members cm
                                  WHERE cm.club_id = cc.club_id
                                    AND CAST(cm.username AS TEXT) = CAST(? AS TEXT))
                      AND NOT EXISTS (SELECT 1 FROM user_blocks ub
                                      WHERE (CAST(ub.blocker AS TEXT) = CAST(? AS TEXT)
                                             AND CAST(ub.blocked AS TEXT) = CAST(cc.creator AS TEXT))
                                         OR (CAST(ub.blocker AS TEXT) = CAST(cc.creator AS TEXT)
                                             AND CAST(ub.blocked AS TEXT) = CAST(? AS TEXT)))  -- Ciclo 12: desafio de par bloqueado nao aparece
                    LIMIT 5
                )
                UNION ALL
                SELECT kind, rn, id, club_id, game_id, sender, display_name, created_at, status, club_name, creator, creator_display, creator_banner, time_control, mode, active_banner, item_id, message, item_price, fee FROM (
                    SELECT 'direct' AS kind,
                           ROW_NUMBER() OVER (ORDER BY c.id DESC) AS rn,
                           CAST(c.id AS INTEGER) AS id, CAST(NULL AS INTEGER) AS club_id, CAST(NULL AS TEXT) AS game_id,
                           CAST(c.sender AS TEXT) AS sender, CAST(u.display_name AS TEXT) AS display_name,
                           CAST(c.created_at AS TEXT) AS created_at, CAST(NULL AS TEXT) AS status,
                           CAST(NULL AS TEXT) AS club_name, CAST(NULL AS TEXT) AS creator,
                           CAST(NULL AS TEXT) AS creator_display, CAST(NULL AS TEXT) AS creator_banner,
                           CAST(c.time_control AS TEXT) AS time_control, CAST(NULL AS TEXT) AS mode,
                           CAST(u.active_banner AS TEXT) AS active_banner, CAST(NULL AS TEXT) AS item_id,
                           CAST(NULL AS TEXT) AS message, CAST(NULL AS INTEGER) AS item_price,
                           CAST(NULL AS INTEGER) AS fee
                    FROM direct_challenges c
                    JOIN users u ON CAST(u.username AS TEXT) = CAST(c.sender AS TEXT)
                    WHERE CAST(c.recipient AS TEXT) = ? AND CAST(c.status AS TEXT) = 'pending'
                      AND CAST(c.created_at AS TEXT) BETWEEN datetime('now', '-{DIRECT_CHALLENGE_TTL_MINUTES} minutes') AND datetime('now', '+{DIRECT_CHALLENGE_FUTURE_TOLERANCE_SECONDS} seconds')
                    LIMIT {DIRECT_CHALLENGE_INCOMING_LIMIT}
                )
                UNION ALL
                SELECT kind, rn, id, club_id, game_id, sender, display_name, created_at, status, club_name, creator, creator_display, creator_banner, time_control, mode, active_banner, item_id, message, item_price, fee FROM (
                    SELECT 'gift' AS kind,
                           ROW_NUMBER() OVER (ORDER BY CAST(gr.created_at AS TEXT) DESC, gr.id DESC) AS rn,
                           CAST(gr.id AS INTEGER) AS id, CAST(NULL AS INTEGER) AS club_id, CAST(NULL AS TEXT) AS game_id,
                           CAST(gr.sender AS TEXT) AS sender, CAST(u.display_name AS TEXT) AS display_name,
                           CAST(gr.created_at AS TEXT) AS created_at, CAST(NULL AS TEXT) AS status,
                           CAST(NULL AS TEXT) AS club_name, CAST(NULL AS TEXT) AS creator,
                           CAST(NULL AS TEXT) AS creator_display, CAST(NULL AS TEXT) AS creator_banner,
                           CAST(NULL AS TEXT) AS time_control, CAST(NULL AS TEXT) AS mode,
                           CAST(NULL AS TEXT) AS active_banner, CAST(gr.item_id AS TEXT) AS item_id,
                           CASE WHEN COALESCE(CAST(gr.moderation_state AS TEXT), '') = '' THEN CAST(gr.message AS TEXT) ELSE '' END AS message, CAST(gr.item_price AS INTEGER) AS item_price,
                           CAST(gr.fee AS INTEGER) AS fee
                    FROM gift_requests gr
                    JOIN users u ON CAST(u.username AS TEXT) = CAST(gr.sender AS TEXT)  -- Beta 121: remetente em BLOB sumia da caixa
                    WHERE CAST(gr.recipient AS TEXT) = ? AND CAST(gr.status AS TEXT) = 'pending'
                      AND CAST(gr.created_at AS TEXT) BETWEEN datetime('now', '-{GIFT_TTL_DAYS} days') AND datetime('now', '+{GIFT_FUTURE_TOLERANCE_DAYS} day')  -- Beta 121: vencido/futuro nao esconde legitimo
                      AND NOT EXISTS (SELECT 1 FROM user_blocks ub
                                      WHERE CAST(ub.blocker AS TEXT) = CAST(? AS TEXT)
                                        AND CAST(ub.blocked AS TEXT) = CAST(gr.sender AS TEXT))  -- Ciclo 12: presente de quem o destinatario bloqueou some (mensagem inclusa); quem nao bloqueou nao perde o presente
                    LIMIT {GIFT_INBOX_LIMIT}
                )
                UNION ALL
                SELECT kind, rn, id, club_id, game_id, sender, display_name, created_at, status, club_name, creator, creator_display, creator_banner, time_control, mode, active_banner, item_id, message, item_price, fee FROM (
                    SELECT 'admin_gift' AS kind,
                           ROW_NUMBER() OVER (ORDER BY pg.id DESC) AS rn,
                           CAST(pg.id AS INTEGER) AS id, CAST(NULL AS INTEGER) AS club_id, CAST(NULL AS TEXT) AS game_id,
                           CAST(NULL AS TEXT) AS sender, CAST(NULL AS TEXT) AS display_name,
                           CAST(pg.expires_at AS TEXT) AS created_at, CAST(pg.gift_type AS TEXT) AS status,
                           CAST(NULL AS TEXT) AS club_name, CAST(pg.sent_by AS TEXT) AS creator,
                           CAST(NULL AS TEXT) AS creator_display, CAST(NULL AS TEXT) AS creator_banner,
                           CAST(NULL AS TEXT) AS time_control, CAST(NULL AS TEXT) AS mode,
                           CAST(NULL AS TEXT) AS active_banner, CAST(pg.item_id AS TEXT) AS item_id,
                           CAST(pg.message AS TEXT) AS message, CAST(pg.amount AS INTEGER) AS item_price,
                           CAST(NULL AS INTEGER) AS fee
                    FROM player_gifts pg
                    WHERE CAST(pg.recipient AS TEXT) = ? AND CAST(pg.status AS TEXT) = 'pending'
                      AND (CAST(pg.expires_at AS TEXT) = '' OR CAST(pg.expires_at AS TEXT) >= ?)
                    ORDER BY pg.id DESC
                    LIMIT {ADMIN_GIFT_INBOX_LIMIT}
                )
            )
            ORDER BY kind ASC, rn ASC
        """, (username, username, username, username, username, username, username, username, username, username, username, username, username, username, _admin_gift_now)).fetchall()  # Ciclo 12: +3 binds do filtro de bloqueio (desafio de clube x2, presente x1); Ciclo 14: +2 (revanche + update)
        # Beta 304/Ciclo 4: separa as 8 listas pelo rotulo do ramo; a ordem
        # interna de cada lista vem do rn do ramo (ORDER BY externo).
        _by_kind = {}
        for _inbox_row in _inbox_rows:
            _by_kind.setdefault(_as_text(_inbox_row['kind']), []).append(_inbox_row)
        rows = _by_kind.get('friend', [])
        rematches = _by_kind.get('rematch', [])
        rematch_updates = _by_kind.get('rematch_update', [])
        club_games = _by_kind.get('club_game', [])
        club_challenges = _by_kind.get('club_challenge', [])
        admin_gifts = _by_kind.get('admin_gift', [])  # Ciclo 4: ramo do UNION
        direct_challenges = _by_kind.get('direct', [])
        gifts = _by_kind.get('gift', [])

    return jsonify({
        "notifications": [
        {"sender": _as_text(row['sender']), "display_name": _as_text(row['display_name']) or _as_text(row['sender']), "created_at": _as_text(row['created_at'])}  # Beta 94
        for row in rows
        ],
        "rematches": [
            {"id": row['id'], "requester": _as_text(row['sender']), "display_name": _as_text(row['display_name']) or _as_text(row['sender']), "created_at": _as_text(row['created_at'])}  # Beta 94
            for row in rematches
        ],
        "rematch_updates": [
            {"id": row['id'], "status": _as_text(row['status']), "game_id": _as_text(row['game_id'])}  # Beta 94
            for row in rematch_updates
        ],
        "club_games": [
            {"game_id": _as_text(row['game_id']), "club_id": row['club_id']} for row in club_games  # Beta 94
        ],
        "club_challenges": [
            {"id": row['id'], "club_id": row['club_id'],
             "club_name": _as_text(row['club_name']),
             "creator": _as_text(row['creator']),
             # Beta 294: criador com nome/capa atuais.
             "creator_display_name": _as_text(row['creator_display']) or _as_text(row['creator']),
             "creator_banner": _as_text(row['creator_banner']),
             "time_control": _as_text(row['time_control']),
             "mode": _as_text(row['mode']),
             "created_at": _as_text(row['created_at'])}
            for row in club_challenges
        ],
        "direct_challenges": [
            {"id": row['id'], "sender": _as_text(row['sender']),
             "display_name": _as_text(row['display_name']) or _as_text(row['sender']),
             "active_banner": _as_text(row['active_banner']),
             "time_control": _as_text(row['time_control']),
             "created_at": _as_text(row['created_at'])}
            for row in direct_challenges
        ],
        "admin_gifts": [
            {
                "id": row['id'],
                # Ciclo 4: colunas reusadas do ramo admin_gift do
                # UNION (status/item_price/creator/created_at).
                "gift_type": _as_text(row['status']),
                "item_id": _as_text(row['item_id']),
                "amount": _safe_int(row['item_price']),
                "message": _as_text(row['message']),
                "sent_by": _as_text(row['creator']),
                "expires_at": _as_text(row['created_at']),
            }
            for row in admin_gifts
        ],
        "gifts": [
            {
                "id": row['id'], "sender": _as_text(row['sender']),  # Beta 94
                "display_name": _as_text(row['display_name']) or _as_text(row['sender']),  # Beta 94
                "item_id": _as_text(row['item_id']), "message": _as_text(row['message']),  # Beta 94
                # Beta 89: preço/taxa crus vazavam texto corrompido no payload.
                "item_price": _safe_int(row['item_price']), "fee": _safe_int(row['fee']),
                # Ciclo 6: moeda junto do total (sino mostrava "· 6"
                # sem dizer se era pentacoin ou camarcoins). Mesma
                # derivacao do estorno (preco+taxa gravados; dual
                # nao tem coluna de moeda). Campo aditivo.
                "currency": ("pentacoins" if _gift_paid_penta(
                    row['item_id'], row['item_price'], row['fee'],
                    SHOP_ITEMS, PENTACOIN_ITEMS) else "camarcoins"),
                "total": _safe_int(row['item_price'])
                + _safe_int(row['fee']),
                "created_at": _as_text(row['created_at'])  # Beta 94
            }
            for row in gifts
        ]
    })

@social_bp.route('/gifts/quote', methods=['POST'])
@rate_limit(max_requests=60, window_seconds=SOCIAL_RATE_WINDOW_SECONDS)
def gift_quote():
    """Confirmacao do presente: item + taxa + total e saldo
    antes/depois, do servidor, valida por 2 minutos."""
    sender = session.get('username')
    if not sender:
        return jsonify({"error": "Entre na sua conta para enviar presentes."}), 401
    data = _json_dict(request.get_json(silent=True))
    recipient = _text_field(data.get('recipient', '')).strip()
    item_id = _text_field(data.get('item_id', '')).strip()
    if 'currency' in data and not isinstance(data.get('currency'), str):
        return jsonify({"error": "Destinatário ou item inválido."}), 400
    _currency = _text_field(data.get('currency', '')).strip()
    if _currency not in ('', 'camarcoins', 'pentacoins'):
        return jsonify({"error": "Destinatário ou item inválido."}), 400
    if _currency == 'pentacoins' and item_id not in PENTACOIN_ITEMS:
        return jsonify({"error": "Destinatário ou item inválido."}), 400
    if _currency == 'camarcoins' and item_id not in SHOP_ITEMS:
        return jsonify({"error": "Destinatário ou item inválido."}), 400
    _penta = (_currency == 'pentacoins'
              or (not _currency and item_id in PENTACOIN_ITEMS))
    item_price = PENTACOIN_ITEMS.get(item_id) if _penta else SHOP_ITEMS.get(item_id)
    if not recipient or recipient == sender or item_price is None:
        return jsonify({"error": "Destinatário ou item inválido."}), 400
    with get_db() as conn:
        recipient = _canonical_username(conn, recipient)
        _child_block = _child_recipient_response(conn, recipient)
        if _child_block:
            return _child_block
        if recipient == sender or not are_friends(conn, sender, recipient):
            return jsonify({"error": "Só é possível enviar presentes a amigos."}), 403
        fee = 1 if _penta else GIFT_FEE_COINS
        if (not _penta and item_id != 'util_gift_fee_voucher'
                and charges_of(conn, sender, 'util_gift_fee_voucher') > 0):
            fee = 0
        quote = _create_quote(
            conn, sender, 'gift', item_id,
            'pentacoins' if _penta else 'camarcoins', item_price,
            fee=fee, recipient=recipient)
    if quote is None:
        return jsonify({"error": "Conta não encontrada."}), 404
    quote['item_name'] = (DUAL_PRICE_ITEM_NAMES.get(item_id)
                          or UTILITY_NAMES.get(item_id))
    return jsonify({"success": True, "quote": quote})


@social_bp.route('/gifts', methods=['POST'])
@rate_limit(max_requests=GIFT_SEND_RATE_LIMIT, window_seconds=SOCIAL_RATE_WINDOW_SECONDS)
def send_gift():
    """Envia item da loja de presente cobrando preco mais taxa. Acesso: logado, so para amigo
    confirmado.
    """
    sender = session.get('username')
    if not sender:
        return jsonify({"error": "Entre na sua conta para enviar presentes."}), 401
    data = _json_dict(request.get_json(silent=True))  # Beta 96: corpo nao-objeto nao e 500
    recipient = _text_field(data.get('recipient', '')).strip()
    item_id = _text_field(data.get('item_id', '')).strip()
    if not isinstance(data.get('message', ''), str) or len(data.get('message', '')) > GIFT_MESSAGE_MAX_CHARS:
        return jsonify({"error": "A mensagem deve ter no máximo 200 caracteres."}), 400
    message = _text_field(data.get('message', '')).strip()  # Beta 99: surrogate não vira 500
    # Ciclo 11 (adversarial P3): bidi/invisivel na mensagem do
    # presente invertia o trecho exibido ao destinatario — mesma
    # regra dos chats (emoji composto/ZWJ legitimo passa).
    if _message_has_unsafe_chars(message):
        return jsonify({"error": "Mensagem inválida."}), 400
    # Beta 294: presente premium cobra pentacoin (+1 de taxa).
    # Ciclo 3 (P11): item preco-duplo respeita a moeda PEDIDA, igual
    # a compra (antes currency=camarcoins debitava pentacoin mesmo
    # assim). Sem currency, o comportamento de sempre: penta se o
    # item esta na tabela premium, senao camarcoins. Moeda que nao
    # tem o item na tabela = invalido, sem debitar nada.
    # Ciclo 4 (A6): currency presente e nao-string (true/numero/
    # null) e recusada — antes _text_field virava '' e cobrava na
    # moeda padrao que o cliente nao pediu. Sem currency, legado.
    if 'currency' in data and not isinstance(data.get('currency'), str):
        return jsonify({"error": "Destinatário ou item inválido."}), 400
    _currency = _text_field(data.get('currency', '')).strip()
    if _currency not in ('', 'camarcoins', 'pentacoins'):
        return jsonify({"error": "Destinatário ou item inválido."}), 400
    if _currency == 'pentacoins' and item_id not in PENTACOIN_ITEMS:
        return jsonify({"error": "Destinatário ou item inválido."}), 400
    if _currency == 'camarcoins' and item_id not in SHOP_ITEMS:
        return jsonify({"error": "Destinatário ou item inválido."}), 400
    _penta = (_currency == 'pentacoins'
              or (not _currency and item_id in PENTACOIN_ITEMS))
    item_price = PENTACOIN_ITEMS.get(item_id) if _penta else SHOP_ITEMS.get(item_id)
    if not recipient or recipient == sender or item_price is None:
        return jsonify({"error": "Destinatário ou item inválido."}), 400

    fee = 1 if _penta else GIFT_FEE_COINS
    total = item_price + fee
    with get_db() as conn:
        recipient = _canonical_username(conn, recipient)  # Beta 128 (500#259)
        if recipient == sender:
            return jsonify({"error": "Destinatário ou item inválido."}), 400
        _child_block = _child_recipient_response(conn, recipient)
        if _child_block:
            return _child_block
        begin_scoped_transaction(conn, f"user:{sender}")  # Beta 298: mesma trava da loja
        _lock_social_pair(conn, sender, recipient)
        if _social_restricted(conn, sender):
            return _social_restricted_response()
        recipient_row = conn.execute(
            "SELECT inventory FROM users WHERE CAST(username AS TEXT) = CAST(? AS TEXT)",
            (recipient,)
        ).fetchone()
        sender_row = conn.execute(
            "SELECT COALESCE(coins, 0) AS coins, COALESCE(pentacoins, 0) AS pentacoins FROM users WHERE CAST(username AS TEXT) = CAST(? AS TEXT)",
            (sender,)
        ).fetchone()
        if not recipient_row or not sender_row:
            return jsonify({"error": "Conta de origem ou destinatário não encontrada."}), 404
        if not are_friends(conn, sender, recipient):
            return jsonify({"error": "Só é possível enviar presentes a amigos."}), 403
        # Beta 72: inventário corrompido vira conjunto vazio, sem 500.
        recipient_inventory = {i for i in _safe_json_list(recipient_row['inventory']) if isinstance(i, str)}
        if item_id in recipient_inventory:
            return jsonify({"error": "Seu amigo já possui este item."}), 409
        # Rodada 350: consumivel/temporario presenteia carga/
        # validade; destinatario no teto recusa ANTES de debitar
        # (presente nao vira moeda travada nem efeito duplicado).
        if item_id in NON_INVENTORY_ITEMS and not can_grant(
                conn, recipient, item_id):
            return jsonify({"error": "Seu amigo já tem o máximo deste item."}), 409
        # Beta 121: 1 pendente por (remetente, destinatário, item) e
        # teto de pendentes por remetente (20) e por destinatário (50,
        # o tamanho da caixa em /notifications) — sem isso, repetir o
        # mesmo presente ou inundar a caixa escondia presente legítimo
        # além do LIMIT e travava moedas em duplicidade. Só conta
        # pendente dentro da validade de 7 dias (vencido aguardando a
        # varredura não bloqueia presente novo).
        _gift_window = ("CAST(status AS TEXT) = 'pending' AND CAST(created_at AS TEXT) "
                        f"BETWEEN datetime('now', '-{GIFT_TTL_DAYS} days') AND datetime('now', '+{GIFT_FUTURE_TOLERANCE_DAYS} day')")
        if conn.execute(
                f"SELECT 1 FROM gift_requests WHERE CAST(sender AS TEXT) = CAST(? AS TEXT) "
                f"AND CAST(recipient AS TEXT) = CAST(? AS TEXT) AND CAST(item_id AS TEXT) = CAST(? AS TEXT) "
                f"AND {_gift_window}",
                (sender, recipient, item_id)).fetchone():
            return jsonify({"error": "Já existe um convite pendente para este jogador."}), 409
        # Beta 319 (latencia): as duas contagens de pendentes (remetente e
        # destinatario) fundidas numa SELECT so — SUM(CASE) sobre a mesma
        # janela _gift_window; a linha X->Y conta nos dois lados como nos
        # COUNTs antigos, e o COALESCE da o 0 sem nenhuma linha na janela.
        # Antes eram 2 COUNTs sequenciais no mesmo envio de presente.
        _gift_counts = conn.execute(
            f"SELECT COALESCE(SUM(CASE WHEN CAST(sender AS TEXT) = CAST(? AS TEXT) THEN 1 ELSE 0 END), 0) AS sender_n, "
            f"COALESCE(SUM(CASE WHEN CAST(recipient AS TEXT) = CAST(? AS TEXT) THEN 1 ELSE 0 END), 0) AS recipient_n "
            f"FROM gift_requests WHERE (CAST(sender AS TEXT) = CAST(? AS TEXT) "
            f"OR CAST(recipient AS TEXT) = CAST(? AS TEXT)) AND {_gift_window}",
            (sender, recipient, sender, recipient)).fetchone()
        _pending_sender = _safe_int(_gift_counts['sender_n'])
        _pending_recipient = _safe_int(_gift_counts['recipient_n'])
        if _pending_sender >= GIFT_MAX_PENDING_PER_SENDER or _pending_recipient >= GIFT_MAX_PENDING_PER_RECIPIENT:
            return jsonify({"error": "Muitas requisições em curto intervalo. Aguarde alguns instantes."}), 429
        # Beta 121: moeda inicial de conta nova não presenteia nas
        # primeiras 24 h (farm de alts); a guarda do débito abaixo
        # repete a conta no SQL.
        # Rodada 350: vale presente sem taxa cobre a taxa de 50
        # camarcoins (presente pentacoin e o proprio vale pagam a
        # taxa normal). So espia a carga aqui; consome depois do
        # debito confirmado, na mesma transacao.
        _use_fee_voucher = (
            not _penta and item_id != 'util_gift_fee_voucher'
            and charges_of(conn, sender, 'util_gift_fee_voucher') > 0)
        if _use_fee_voucher:
            fee = 0
            total = item_price
        locked = 0 if _penta else _welcome_coins_locked(conn, sender)
        _balance = _safe_int(sender_row['pentacoins'] if _penta else sender_row['coins'], 0)
        if _balance < total + locked:
            return jsonify({"error": "Saldo insuficiente para o item e a taxa de emissão."}), 400

        # (C) confirmacao obrigatoria: quote amarra item/moeda/
        # destinatario/total (item+taxa); idempotencia pelo extrato.
        _idem_key = data.get('idempotency_key')
        if _idem_key is not None and (not isinstance(_idem_key, str)
                                      or len(_idem_key) > 80):
            return jsonify({"error": "Destinatário ou item inválido."}), 400
        _idem_key = (_idem_key or '').strip() or None
        if _idem_key and conn.execute(
                "SELECT 1 FROM wallet_ledger WHERE "
                "CAST(username AS TEXT) = ? AND idempotency_key = ?",
                (sender, _idem_key)).fetchone():
            _fresh0 = conn.execute(
                "SELECT coins, pentacoins FROM users WHERE "
                "CAST(username AS TEXT) = CAST(? AS TEXT)",
                (sender,)).fetchone()
            return jsonify({"success": True, "already_processed": True,
                            "coins": _safe_int(_fresh0['coins']),
                            "pentacoins": _safe_int(_fresh0['pentacoins'])})
        _quote = _claim_quote(
            conn, sender, data.get('quote_token'), 'gift', item_id,
            'pentacoins' if _penta else 'camarcoins', recipient)
        if (_quote is None or _safe_int(_quote['total']) != total
                or _safe_int(_quote['price']) != item_price
                or _safe_int(_quote['fee']) != fee):
            conn.rollback()
            return jsonify({
                "error": "Confirme o presente de novo para continuar.",
                "code": "confirmation_required"}), 409
        # Beta 64 (bug profundo): o débito ia sem conferir o rowcount. No
        # PostgreSQL, um gasto concorrente com trava por escopo (a compra
        # usa user:{username}) podia drenar o saldo entre a leitura acima e
        # este UPDATE — o UPDATE guardado casava 0 linhas e o presente era
        # criado mesmo assim (item de graça). Sem reivindicar o débito
        # (rowcount == 1), nada é inserido.
        debit = conn.execute(
            # Beta 121: a guarda exige total + travado, p/ gasto
            # concorrente não drenar a parte transferível e o presente
            # sair das moedas iniciais.
            "UPDATE users SET " + ("pentacoins" if _penta else "coins") +
            " = COALESCE(" + ("pentacoins" if _penta else "coins") +
            ", 0) - ? WHERE CAST(username AS TEXT) = CAST(? AS TEXT) AND COALESCE(" +
            ("pentacoins" if _penta else "coins") + ", 0) >= ?",
            (total, sender, total + locked)
        )
        if debit.rowcount != 1:
            conn.rollback()
            return jsonify({"error": "Saldo insuficiente para o item e a taxa de emissão."}), 400
        if _use_fee_voucher and not consume_charge(
                conn, sender, 'util_gift_fee_voucher'):
            conn.rollback()
            return jsonify({"error": "Saldo insuficiente para o item e a taxa de emissão."}), 400
        # Beta 134 (500#249): id do presente na resposta, para o
        # remetente poder cancelar (POST /gifts/cancel) sem depender
        # da caixa de notificacoes do destinatario.
        gift_id = conn.execute("""
            INSERT INTO gift_requests (sender, recipient, item_id, message, item_price, fee)
            VALUES (?, ?, ?, ?, ?, ?)
        """, (sender, recipient, item_id, message, item_price, fee)).lastrowid
        # Beta 129 (500#252): saldo relido apos o debito (gasto concorrente
        # com outra trava fazia a resposta mentir o saldo exibido).
        _fresh = conn.execute("SELECT coins, pentacoins FROM users WHERE CAST(username AS TEXT) = CAST(? AS TEXT)", (sender,)).fetchone()
        remaining = _safe_int(_fresh['coins'], 0) if _fresh else _safe_int(sender_row['coins'], 0)
        remaining_penta = _safe_int(_fresh['pentacoins'], 0) if _fresh else _safe_int(sender_row['pentacoins'], 0)
        _record_ledger(conn, sender,
                       'pentacoins' if _penta else 'camarcoins',
                       -total,
                       remaining_penta if _penta else remaining,
                       'gift', 'gift_request', gift_id,
                       idempotency_key=_idem_key, detail=item_id)

    return jsonify({"success": True, "gift_id": gift_id, "coins": remaining,
                    "pentacoins": remaining_penta, "total_charged": total,
                    # Ciclo 3 (P11): moeda cobrada, p/ a tela confirmar.
                    "currency": 'pentacoins' if _penta else 'camarcoins',
                    # Ciclo 5: item/preco/taxa/nome completo (dual) na
                    # resposta — front confirma moeda+total+nome sem
                    # derivar do id; item_name null = nome local da tela.
                    "item_id": item_id,
                    "item_name": DUAL_PRICE_ITEM_NAMES.get(item_id) or UTILITY_NAMES.get(item_id),
                    "item_price": item_price, "fee": fee})

def _refund_duplicate_gifts(conn, recipient, item_id, exclude_id):
    """Beta 106 (300#70): devolve presentes pendentes do MESMO item para o
    MESMO destinatário, de outros remetentes, quando o item passa a ser
    dele (aceite ou já possuía). Sem isso, aceitar o presente de um
    remetente deixava o do outro pendente e as moedas dele travadas até
    7 dias — ou até ele responder e levar 409. O estorno só sai com a
    reivindicação confirmada (rowcount=1), como nos demais ramos."""
    item_id = _as_text(item_id)
    for row in conn.execute("""
        SELECT id, sender, item_id, item_price, fee FROM gift_requests
        WHERE CAST(recipient AS TEXT) = ? AND CAST(item_id AS TEXT) = ? AND id != ? AND CAST(status AS TEXT) = 'pending'
    """, (recipient, item_id, exclude_id)).fetchall():
        claimed = conn.execute("""
            UPDATE gift_requests SET status = 'declined', responded_at = CURRENT_TIMESTAMP
            WHERE id = ? AND CAST(status AS TEXT) = 'pending'
        """, (row['id'],))
        if claimed.rowcount == 1:
            _refund_gift_to_sender(conn, row)


@social_bp.route('/gifts/respond', methods=['POST'])
@rate_limit(max_requests=GIFT_ACTION_RATE_LIMIT, window_seconds=SOCIAL_RATE_WINDOW_SECONDS)
def respond_gift():
    """Aceita ou recusa presente pendente (recusa estorna o remetente). Acesso: logado destinatario
    do presente.
    """
    recipient = session.get('username')
    if not recipient:
        return jsonify({"error": "Entre na sua conta para responder ao presente."}), 401
    data = _json_dict(request.get_json(silent=True))  # Beta 96: corpo nao-objeto nao e 500
    gift_id = parse_bounded_integer(data.get('gift_id'), 1, 2_147_483_647)
    accept = data.get('accept')
    if gift_id is None or not isinstance(accept, bool):
        return jsonify({"error": "Resposta ao presente inválida."}), 400

    with get_db() as conn:
        # Beta 64: trava por usuário (a mesma da compra), não a global.
        # Inventário é lido-e-gravado aqui e na compra; no PostgreSQL a
        # trava global não serializa contra a trava por escopo da compra e
        # um dos dois podia sobrescrever o inventário do outro (item pago
        # sumindo). Com o mesmo escopo, os dois fluxos se excluem. Os
        # estornos ao remetente são incrementos atômicos (coins + ?), que
        # não precisam da trava dele.
        begin_scoped_transaction(conn, f"user:{recipient}")
        # Beta 153 (300#101): colunas explicitas (as lidas abaixo e no
        # estorno), sem SELECT * mudar o payload a cada coluna nova.
        gift = conn.execute("""
            SELECT id, sender, item_id, message, item_price, fee, created_at
            FROM gift_requests
            WHERE id = ? AND CAST(recipient AS TEXT) = ? AND CAST(status AS TEXT) = 'pending'
        """, (gift_id, recipient)).fetchone()
        if not gift:
            return jsonify({"error": "Presente não encontrado ou já respondido."}), 404
        # Ciclo 12 (adversarial P3): presente pendente anterior ao
        # bloqueio (ou gravado por escritor externo) nao aceita se o
        # destinatario bloqueou o remetente — recusa com estorno 1x,
        # como a recusa normal. Recusar segue livre (ramo abaixo) e
        # presente de quem bloqueou o destinatario segue aceitavel:
        # quem nao bloqueou nao perde o presente.
        if accept and block_between(
                conn, recipient, _as_text(gift['sender'])) == 'out':
            claimed_blocked = conn.execute("""
                UPDATE gift_requests SET status = 'declined', responded_at = CURRENT_TIMESTAMP
                WHERE id = ? AND CAST(status AS TEXT) = 'pending'
            """, (gift_id,))
            if claimed_blocked.rowcount != 1:
                conn.rollback()
                return jsonify({"error": "Presente não encontrado ou já respondido."}), 404
            _refund_gift_to_sender(conn, gift)
            return jsonify({"error": "Presente não encontrado ou já respondido."}), 404
        # Beta 116 (S2): item_id decodificado UMA vez. Em BLOB ele não
        # casava o inventário (conjunto de str) e o json.dumps do aceite
        # estourava 500 depois da reivindicação; item fora do catálogo
        # (legado/corrompido) era entregue ao inventário como se valesse.
        item_id = _as_text(gift['item_id'])
        # Beta 115: created_at ilegível/futuro expira (fail-closed);
        # a comparação SQL antiga era falsa e travava as moedas.
        expired = _timestamp_expired(gift['created_at'], days=GIFT_TTL_DAYS)
        if expired:
            # Beta 59: estorno só quando o UPDATE reivindicou o presente
            # (rowcount=1), como na varredura de expirados em /notifications.
            claimed_expired = conn.execute("""
                UPDATE gift_requests SET status = 'expired', responded_at = CURRENT_TIMESTAMP
                WHERE id = ? AND CAST(status AS TEXT) = 'pending'
            """, (gift_id,))
            if claimed_expired.rowcount != 1:
                # Beta 128 (500#251): outra varredura reivindicou antes;
                # não afirmar expiração/estorno que não fizemos.
                conn.rollback()
                return jsonify({"error": "Presente não encontrado ou já respondido."}), 404
            _refund_gift_to_sender(conn, gift)
            return jsonify({"error": "O presente expirou e o valor foi devolvido ao remetente."}), 410

        if not accept:
            claimed_declined = conn.execute("""
                UPDATE gift_requests SET status = 'declined', responded_at = CURRENT_TIMESTAMP
                WHERE id = ? AND CAST(status AS TEXT) = 'pending'
            """, (gift_id,))
            if claimed_declined.rowcount != 1:
                conn.rollback()  # Beta 128 (500#251): sucesso falso fora
                return jsonify({"error": "Presente não encontrado ou já respondido."}), 404
            _refund_gift_to_sender(conn, gift)
            return jsonify({"success": True, "status": "declined"})

        user = conn.execute(
            "SELECT inventory FROM users WHERE CAST(username AS TEXT) = ?",
            (recipient,)
        ).fetchone()
        if not user:
            # Beta 128 (500#251): conta apagada/sessão órfã era 500
            # (user['inventory'] em None); presente segue pendente.
            conn.rollback()
            return jsonify({"error": "Conta não encontrada."}), 404
        inventory = {i for i in _safe_json_list(user['inventory']) if isinstance(i, str)}  # Beta 72: JSON corrompido não derruba
        # Beta 116 (S2): item desconhecido é recusado e estornado pelo
        # mesmo caminho do já-possui, ANTES de reivindicar como aceito.
        is_coin_gift = item_id in ('__camarcoins__', '__pentacoins__')
        is_valid_gift_item = is_coin_gift or (item_id in SHOP_ITEMS) or (item_id in PENTACOIN_ITEMS)
        # Rodada 350: destinatario encheu o teto entre envio e
        # aceite: presente FICA pendente (remetente pode cancelar
        # com estorno), sem reivindicar nem duplicar efeito.
        if (is_valid_gift_item and item_id in NON_INVENTORY_ITEMS
                and not can_grant(conn, recipient, item_id)):
            return jsonify({"error": "Você já tem o máximo deste item. Use o que tem e aceite depois."}), 409
        if not is_valid_gift_item or (not is_coin_gift and item_id in inventory):
            # Beta 59: idem — estorno só com a reivindicação confirmada.
            claimed_owned = conn.execute("""
                UPDATE gift_requests SET status = 'declined', responded_at = CURRENT_TIMESTAMP
                WHERE id = ? AND CAST(status AS TEXT) = 'pending'
            """, (gift_id,))
            if claimed_owned.rowcount != 1:
                conn.rollback()  # Beta 128 (500#251)
                return jsonify({"error": "Presente não encontrado ou já respondido."}), 404
            _refund_gift_to_sender(conn, gift)
            # Beta 106 (300#70): já tinha o item antes — as demais
            # duplicatas pendentes também são devolvidas agora.
            _refund_duplicate_gifts(conn, recipient, item_id, gift['id'])
            if not is_valid_gift_item:
                return jsonify({"error": "Este item não está mais disponível; o presente foi devolvido ao remetente."}), 409
            return jsonify({"error": "Você já possui este item; o presente foi devolvido ao remetente."}), 409

        # Beta 64: reivindicar ANTES de entregar. Antes o inventário era
        # gravado primeiro e o UPDATE de aceite ia sem conferir rowcount —
        # se o presente já tivesse sido respondido por outro caminho, o
        # item era entregue de novo. Agora só entrega com a reivindicação
        # confirmada (rowcount == 1), como nos ramos de recusa/expirado.
        claimed_accept = conn.execute("""
            UPDATE gift_requests SET status = 'accepted', responded_at = CURRENT_TIMESTAMP
            WHERE id = ? AND CAST(status AS TEXT) = 'pending'
        """, (gift_id,))
        if claimed_accept.rowcount != 1:
            conn.rollback()
            return jsonify({"error": "Presente não encontrado ou já respondido."}), 404
        # Beta 79: escrita guardada pelo inventário lido, com releitura e
        # união (padrão do promo da Beta 66 e do grant da Beta 78). A trava
        # daqui é user:{recipient} e a do promo unlock_all é a global — no
        # PostgreSQL não serializam, e a escrita absoluta apagava os itens
        # do código promo (a linha em promo_redemptions já consumida).
        if is_coin_gift:
            gift_amount = max(1, int(gift['item_price'] or 0))
            col_name = 'pentacoins' if item_id == '__pentacoins__' else 'coins'
            conn.execute(
                # Ciclo 10 (integracao): clamp int4 idem estorno/creditos.
                f"UPDATE users SET {col_name} = CASE WHEN COALESCE(CAST({col_name} AS INTEGER), 0) > 2147483647 - ? THEN 2147483647 ELSE COALESCE(CAST({col_name} AS INTEGER), 0) + ? END WHERE CAST(username AS TEXT) = ?",
                (gift_amount, gift_amount, recipient),
            )
            sender_display_name = display_name_of(
                player_identities(conn, [gift['sender']]), gift['sender'])
            return jsonify({
                "success": True,
                "status": "accepted",
                "item_id": item_id,
                "gift_amount": gift_amount,
                "sender": gift['sender'],
                "sender_display_name": sender_display_name,
            })
        if item_id in NON_INVENTORY_ITEMS:
            # Rodada 350: concede carga/validade; duplicatas
            # pendentes NAO sao estornadas (podem empilhar ate o
            # teto, conferido em cada aceite).
            if not grant_utility(conn, recipient, item_id):
                conn.rollback()
                return jsonify({"error": "Você já tem o máximo deste item. Use o que tem e aceite depois."}), 409
            sender_display_name = display_name_of(
                player_identities(conn, [gift['sender']]), gift['sender'])
            return jsonify({
                "success": True, "status": "accepted",
                "item_id": item_id,
                "sender": _as_text(gift['sender']),
                "sender_display_name": sender_display_name,
                "message": _as_text(gift['message'])})
        raw_inventory = user['inventory']
        applied_inv = False
        # Beta 81: 10 tentativas guardadas (eram 3) antes do último recurso
        # sem guarda abaixo — colisão 10x seguida é muito menos provável
        # que 3x quando promo/compra disputam o mesmo inventário no PG.
        for _attempt in range(GIFT_INVENTORY_WRITE_ATTEMPTS):
            inventory = {i for i in _safe_json_list(raw_inventory) if isinstance(i, str)}
            inventory.add(item_id)
            updated_inv = conn.execute(
                # Inventário em BLOB: CAST na guarda e parâmetro
                # decodificado, senão texto nunca casa com BLOB.
                "UPDATE users SET inventory = ? WHERE CAST(username AS TEXT) = ? AND COALESCE(CAST(inventory AS TEXT), '') = COALESCE(?, '')",
                (json.dumps(sorted(inventory)), recipient, _as_text(raw_inventory)))
            if updated_inv.rowcount == 1:
                applied_inv = True
                break
            fresh_user = conn.execute(
                "SELECT inventory FROM users WHERE CAST(username AS TEXT) = ?", (recipient,)).fetchone()
            if not fresh_user:
                break
            raw_inventory = fresh_user['inventory']
        if not applied_inv:
            # Ciclo 2: sem ultimo recurso sem guarda (apagava item de
            # escritor concorrente). Rollback devolve o presente a
            # pending e o destinatario repete o toque.
            conn.rollback()
            return jsonify({"error": "Seu inventário mudou; tente de novo."}), 409
        # Beta 106 (300#70): o destinatário agora tem o item — as demais
        # duplicatas pendentes do mesmo item são devolvidas na hora.
        _refund_duplicate_gifts(conn, recipient, item_id, gift['id'])
        # Beta 294: nome atual do remetente resolvido AINDA com a
        # conexao aberta (o retorno abaixo ja esta fora do bloco;
        # consultar depois derrubava o aceite com banco fechado).
        sender_display_name = display_name_of(
            player_identities(conn, [gift['sender']]), gift['sender'])

    return jsonify({
        # Beta 95: BLOB nestes campos derrubava o jsonify DEPOIS de entregar.
        "success": True, "status": "accepted", "item_id": item_id,
        "sender": _as_text(gift['sender']),
        "sender_display_name": sender_display_name,
        "message": _as_text(gift['message'])
    })

@social_bp.route('/gifts/cancel', methods=['POST'])
@rate_limit(max_requests=GIFT_ACTION_RATE_LIMIT, window_seconds=SOCIAL_RATE_WINDOW_SECONDS)
def cancel_gift():
    """Beta 134 (500#249): remetente cancela presente ainda pendente
    e recebe o estorno na hora, sem esperar recusa/expiracao de 7
    dias. Espelha o respond_gift: so reivindica com rowcount=1 na
    transicao pending -> cancelled, e o estorno (clampado por
    _gift_refund_amount) so sai com a reivindicacao confirmada —
    segundo cancelamento, terceiro ou destinatario tentando
    cancelar caem no mesmo 404, sem estorno duplo. Acesso: logado remetente do presente ainda pendente."""
    sender = session.get('username')
    if not sender:
        return jsonify({"error": "Entre na sua conta para cancelar o presente."}), 401
    data = _json_dict(request.get_json(silent=True))  # Beta 96: corpo nao-objeto nao e 500
    gift_id = parse_bounded_integer(data.get('gift_id'), 1, 2_147_483_647)
    if gift_id is None:
        return jsonify({"error": "Cancelamento de presente inválido."}), 400

    with get_db() as conn:
        begin_scoped_transaction(conn, f"gift:{gift_id}")  # Beta 298
        begin_scoped_transaction(conn, f"user:{sender}")  # estorno na mesma trava da loja
        # So o remetente enxerga o presente aqui: para qualquer
        # outra pessoa (inclusive o destinatario) ele nao existe.
        # Beta 153 (300#101): idem — so o que o estorno le.
        gift = conn.execute("""
            SELECT id, sender, item_id, item_price, fee
            FROM gift_requests
            WHERE id = ? AND CAST(sender AS TEXT) = ? AND CAST(status AS TEXT) = 'pending'
        """, (gift_id, sender)).fetchone()
        if not gift:
            return jsonify({"error": "Presente não encontrado ou já respondido."}), 404
        claimed = conn.execute("""
            UPDATE gift_requests SET status = 'cancelled', responded_at = CURRENT_TIMESTAMP
            WHERE id = ? AND CAST(status AS TEXT) = 'pending'
        """, (gift_id,))
        if claimed.rowcount != 1:
            # Outra transacao respondeu/expirou/cancelou antes:
            # nenhum estorno nosso, sucesso falso fora.
            conn.rollback()
            return jsonify({"error": "Presente não encontrado ou já respondido."}), 404
        refunded = _refund_gift_to_sender(conn, gift, sender)
        # Saldo relido apos o estorno, como no envio (Beta 129).
        _fresh = conn.execute(
            "SELECT coins FROM users WHERE CAST(username AS TEXT) = CAST(? AS TEXT)",
            (sender,)).fetchone()
        coins = _safe_int(_fresh['coins'], 0) if _fresh else None

    return jsonify({"success": True, "status": "cancelled",
                    "gift_id": gift_id, "refunded": refunded, "coins": coins})


@social_bp.route('/friends/request', methods=['POST'])
@rate_limit(max_requests=FRIEND_REQUEST_SEND_RATE_LIMIT, window_seconds=SOCIAL_RATE_WINDOW_SECONDS)
def send_friend_request():
    """Envia pedido de amizade. Acesso: logado; bloqueio em qualquer sentido recusa sem revelar."""
    data = _json_dict(request.get_json(silent=True))  # Beta 96: corpo nao-objeto nao e 500
    sender = session.get('username')
    recipient = _text_field(data.get('recipient', '')).strip()

    if not sender:
        return jsonify({"error": "Não autenticado."}), 401
    if not recipient or sender == recipient:
        return jsonify({"error": "Pedido de amizade inválido."}), 400

    with get_db() as conn:
        if _social_restricted(conn, sender):
            return _social_restricted_response()
        recipient = _canonical_username(conn, recipient)  # Beta 128 (500#259)
        if recipient == sender:
            return jsonify({"error": "Pedido de amizade inválido."}), 400
        _child_block = _child_recipient_response(conn, recipient)
        if _child_block:
            return _child_block
        _lock_social_pair(conn, sender, recipient)  # Beta 298
        # Beta 299 (latencia): existencia dos dois, bloqueio nos dois
        # sentidos, amizade e os dois tetos de pendentes numa consulta
        # so (antes 7 idas ao banco; em producao cada uma e um
        # round-trip Render<->Neon, padrao da Beta 298 no desafio).
        # A ORDEM das respostas nao muda: remetente, destinatario,
        # bloqueio, amizade; os tetos seguem depois de reverso/
        # existente, como antes. Bloqueio mutuo devolve 'out' (quem
        # bloqueou) igual ao block_between da Beta 147: quem foi
        # bloqueado ve o mesmo 404 de conta inexistente; quem
        # bloqueou recebe invalido generico.
        _friend_window = ("CAST(status AS TEXT) = 'pending' AND CAST(created_at AS TEXT) "
                          f"BETWEEN datetime('now', '-{FRIEND_REQUEST_TTL_DAYS} days') AND datetime('now', '+{FRIEND_REQUEST_FUTURE_TOLERANCE_DAYS} day')")
        checks = conn.execute(f"""
            SELECT
              EXISTS(SELECT 1 FROM users WHERE CAST(username AS TEXT) = CAST(? AS TEXT)) AS source_exists,
              EXISTS(SELECT 1 FROM users WHERE CAST(username AS TEXT) = CAST(? AS TEXT)) AS target_exists,
              EXISTS(SELECT 1 FROM user_blocks WHERE CAST(blocker AS TEXT) = CAST(? AS TEXT) AND CAST(blocked AS TEXT) = CAST(? AS TEXT)) AS block_out,
              EXISTS(SELECT 1 FROM user_blocks WHERE CAST(blocker AS TEXT) = CAST(? AS TEXT) AND CAST(blocked AS TEXT) = CAST(? AS TEXT)) AS block_in,
              EXISTS(SELECT 1 FROM friend_requests WHERE CAST(status AS TEXT) = 'accepted' AND (
                  (CAST(sender AS TEXT) = CAST(? AS TEXT) AND CAST(recipient AS TEXT) = CAST(? AS TEXT))
                  OR (CAST(sender AS TEXT) = CAST(? AS TEXT) AND CAST(recipient AS TEXT) = CAST(? AS TEXT))
              )) AS friends,
              (SELECT COUNT(*) FROM friend_requests WHERE CAST(sender AS TEXT) = CAST(? AS TEXT) AND {_friend_window}) AS pending_sent,
              (SELECT COUNT(*) FROM friend_requests WHERE CAST(recipient AS TEXT) = CAST(? AS TEXT) AND {_friend_window}) AS pending_received
        """, (sender, recipient, sender, recipient, recipient, sender,
              sender, recipient, recipient, sender, sender, recipient)).fetchone()
        if not checks['source_exists']:
            return jsonify({"error": "Conta remetente não encontrada."}), 404
        if not checks['target_exists']:
            return jsonify({"error": "Usuário não encontrado."}), 404
        if checks['block_out']:
            return jsonify({"error": "Pedido de amizade inválido."}), 400
        if checks['block_in']:
            return jsonify({"error": "Usuário não encontrado."}), 404
        if checks['friends']:
            return jsonify({"error": "Este usuário já é seu amigo."}), 400

        # Beta 121 (500#253): pedido expira em 30 dias (fail-closed:
        # ilegível ou futuro além de 1 dia também). Pedido recíproco
        # vencido não vira amizade sozinho; ele é marcado 'expired'
        # (sem cooldown de recusa — ninguém recusou) e o pedido novo
        # segue o caminho normal abaixo.
        reverse = conn.execute(
            "SELECT created_at FROM friend_requests WHERE CAST(sender AS TEXT) = CAST(? AS TEXT) AND CAST(recipient AS TEXT) = CAST(? AS TEXT) AND CAST(status AS TEXT) = 'pending'",
            (recipient, sender)
        ).fetchone()
        if reverse and not _timestamp_expired(reverse['created_at'], days=FRIEND_REQUEST_TTL_DAYS):
            # Beta 294 (relato 19:10): pedido reciproco NAO aceita
            # sozinho. Fica pendente ate o destinatario aceitar ou
            # recusar nas notificacoes (persistido no servidor).
            return jsonify({"success": True, "accepted": False,
                            "pending_incoming": True,
                            "message": "Esta pessoa já te enviou um pedido. Aceite ou recuse nas notificações."})
        if reverse:
            conn.execute(
                "UPDATE friend_requests SET status = 'expired' WHERE CAST(sender AS TEXT) = CAST(? AS TEXT) AND CAST(recipient AS TEXT) = CAST(? AS TEXT) AND CAST(status AS TEXT) = 'pending'",
                (recipient, sender)
            )

        # Beta 120: teto de 20 pedidos pendentes enviados (spam de
        # pedidos sem limite) e cooldown de 24 h por par após recusa —
        # a linha 'declined' fica gravada com created_at = instante da
        # recusa (todas as consultas filtram pending/accepted, então
        # ela não aparece em lista/notificação/amizade). Passado o
        # cooldown, o reenvio reativa a mesma linha.
        existing = conn.execute(
            "SELECT status, created_at FROM friend_requests WHERE CAST(sender AS TEXT) = CAST(? AS TEXT) AND CAST(recipient AS TEXT) = CAST(? AS TEXT)",
            (sender, recipient)
        ).fetchone()
        existing_status = _as_text(existing['status']) if existing else ''
        # Beta 121: pendente vencido (30 d) não trava o par para sempre
        # em "Pedido já enviado" — o reenvio reativa a mesma linha com
        # data nova (sujeito aos tetos abaixo, como pedido novo).
        if existing_status == 'pending' and \
                not _timestamp_expired(existing['created_at'], days=FRIEND_REQUEST_TTL_DAYS):
            return jsonify({"error": "Pedido já enviado."}), 400
        if existing_status == 'accepted':
            return jsonify({"error": "Este usuário já é seu amigo."}), 400
        if existing_status == 'declined':
            declined_at = _club_parse_text(_as_text(existing['created_at']))
            import datetime as _dt_friend
            # Data ilegível não bloqueia para sempre (reativa e regrava);
            # data no futuro conta como recusa recente (fail-closed).
            if declined_at is not None and \
                    _utcnow_naive() - declined_at < _dt_friend.timedelta(hours=FRIEND_DECLINE_COOLDOWN_HOURS):
                return jsonify({"error": "Este pedido foi recusado recentemente. Aguarde 24 horas para enviar de novo."}), 429
        # Beta 121: os tetos só contam pendente dentro da validade —
        # vencido aguardando reativação/expiração não ocupa vaga. Teto
        # por destinatário (50, o tamanho da caixa) além do de
        # remetente: inundar um destinatário escondia pedido legítimo
        # além do LIMIT da lista/notificação.
        # Beta 299: os dois contadores vieram na consulta fundida
        # acima (checks); a janela _friend_window e a mesma. O UPDATE
        # de reverso vencido acima nao muda os contadores: a linha do
        # reverso nao e sender=remetente nem recipient=destinatario
        # desta requisicao.
        if _safe_int(checks['pending_sent']) >= FRIEND_MAX_PENDING_SENT:
            return jsonify({"error": "Você já tem 20 pedidos de amizade pendentes. Aguarde as respostas."}), 429
        if _safe_int(checks['pending_received']) >= FRIEND_MAX_PENDING_RECEIVED:
            return jsonify({"error": "Muitas requisições em curto intervalo. Aguarde alguns instantes."}), 429
        if existing:
            claimed = conn.execute(
                # Beta 121: reativa declined/expired/pending-vencido e
                # status corrompido/NULL; accepted nunca (já retornou).
                "UPDATE friend_requests SET status = 'pending', created_at = CURRENT_TIMESTAMP "
                "WHERE CAST(sender AS TEXT) = CAST(? AS TEXT) AND CAST(recipient AS TEXT) = CAST(? AS TEXT) "
                "AND COALESCE(CAST(status AS TEXT), '') != 'accepted'",
                (sender, recipient))
            if claimed.rowcount != 1:
                return jsonify({"error": "Pedido já enviado."}), 400
        else:
            conn.execute(
                "INSERT INTO friend_requests (sender, recipient, status) VALUES (?, ?, 'pending')",
                (sender, recipient)
            )

    return jsonify({"success": True, "message": "Pedido de amizade enviado!"})

@social_bp.route('/friends/respond', methods=['POST'])
@rate_limit(max_requests=FRIEND_ACTION_RATE_LIMIT, window_seconds=SOCIAL_RATE_WINDOW_SECONDS)
def respond_friend_request():
    """Aceita ou recusa pedido de amizade pendente. Acesso: logado destinatario do pedido."""
    data = _json_dict(request.get_json(silent=True))  # Beta 96: corpo nao-objeto nao e 500
    recipient = session.get('username')
    sender = _text_field(data.get('sender', '')).strip()
    accept = data.get('accept')
    if not isinstance(accept, bool):  # Beta 95: 'true'/1/ausente não vira recusa destrutiva
        return jsonify({"error": "Resposta inválida."}), 400
    if not recipient:
        return jsonify({"error": "Não autenticado."}), 401

    with get_db() as conn:
        # Beta 59 (bug profundo): esta era a única resposta sem trava. Aceitar
        # e recusar ao mesmo tempo (duplo toque, duas abas) lia 'pending' nas
        # duas, e o DELETE da recusa apagava a amizade recém-aceita — as duas
        # respostas saiam como sucesso. Agora a transação serializa e o
        # UPDATE/DELETE só vale sobre o pedido ainda pendente (rowcount
        # conferido): a segunda resposta recebe 404 "já respondido".
        sender = _canonical_username(conn, sender)
        if sender == recipient:
            return jsonify({"error": "Resposta inválida."}), 400
        _lock_social_pair(conn, sender, recipient)  # Beta 298: trava do par
        req = conn.execute(
            "SELECT created_at FROM friend_requests WHERE CAST(sender AS TEXT) = CAST(? AS TEXT) AND CAST(recipient AS TEXT) = CAST(? AS TEXT) AND CAST(status AS TEXT) = 'pending'",
            (sender, recipient)
        ).fetchone()
        if not req:
            return jsonify({"error": "Pedido não encontrado."}), 404
        # Beta 121 (500#253): pedido com mais de 30 dias (ou data
        # ilegível/futura distante) expira aqui, fail-closed — aceitar
        # pedido esquecido de meses atrás não é consentimento atual.
        # Vira 'expired', não 'declined': sem cooldown p/ quem pediu.
        if _timestamp_expired(req['created_at'], days=FRIEND_REQUEST_TTL_DAYS):
            conn.execute(
                "UPDATE friend_requests SET status = 'expired' WHERE CAST(sender AS TEXT) = CAST(? AS TEXT) AND CAST(recipient AS TEXT) = CAST(? AS TEXT) AND CAST(status AS TEXT) = 'pending'",
                (sender, recipient))
            return jsonify({"error": "Pedido não encontrado."}), 404

        if accept and not conn.execute(
                "SELECT 1 FROM users WHERE CAST(username AS TEXT) = CAST(? AS TEXT)",
                (sender,)).fetchone():
            # Beta 133 (500#247): pedido de conta que nao existe mais
            # (apagada/corrompida) nao vira amizade fantasma; expira.
            conn.execute(
                "UPDATE friend_requests SET status = 'expired' WHERE CAST(sender AS TEXT) = CAST(? AS TEXT) AND CAST(recipient AS TEXT) = CAST(? AS TEXT) AND CAST(status AS TEXT) = 'pending'",
                (sender, recipient))
            return jsonify({"error": "Pedido não encontrado."}), 404
        if accept:
            claimed = conn.execute(
                "UPDATE friend_requests SET status = 'accepted' WHERE CAST(sender AS TEXT) = CAST(? AS TEXT) AND CAST(recipient AS TEXT) = CAST(? AS TEXT) AND CAST(status AS TEXT) = 'pending'",
                (sender, recipient))
        else:
            # Beta 120: recusa NÃO apaga a linha — vira 'declined' com
            # created_at = instante da recusa, para o cooldown de 24 h
            # do reenvio (antes recusar e reenviar era spam infinito).
            claimed = conn.execute(
                "UPDATE friend_requests SET status = 'declined', created_at = CURRENT_TIMESTAMP WHERE CAST(sender AS TEXT) = CAST(? AS TEXT) AND CAST(recipient AS TEXT) = CAST(? AS TEXT) AND CAST(status AS TEXT) = 'pending'",
                (sender, recipient))
        if claimed.rowcount != 1:
            conn.rollback()
            return jsonify({"error": "Pedido já respondido."}), 404

    return jsonify({"success": True})

@social_bp.route('/friends', methods=['GET'])
@rate_limit(max_requests=SOCIAL_READ_RATE_LIMIT, window_seconds=SOCIAL_RATE_WINDOW_SECONDS)
def list_friends():
    """Amigos confirmados com detalhes e pedidos recebidos. Acesso: logado (so os proprios)."""
    username = session.get('username')
    if not username:
        return jsonify({"error": "Não autenticado."}), 401
    with get_db() as conn:
        # Beta 128 (500#255): DISTINCT + JOIN users — linhas recíprocas
        # legadas duplicavam o amigo e conta apagada entrava em
        # 'friends' mas sumia de 'friend_details' (payload incoerente).
        # Subconsulta: no PostgreSQL, DISTINCT + ORDER BY LOWER(friend)
        # (traducao do COLLATE NOCASE) e erro; ordenar fora resolve.
        # Beta 314 (latencia): lista + detalhes numa SELECT so — antes
        # eram 2 statements (nomes, depois detalhes com IN (...)); o
        # JOIN externo traz as colunas do detalhe na mesma leitura.
        # users.username e UNIQUE (e LOWER unico), entao o JOIN nao
        # duplica amigo. Ordem, LIMIT, DISTINCT e predicados iguais.
        # Beta 306: com opt-in, le so o hash gravado (padrao Beta 305).
        known_hashes = _known_avatar_hashes()  # Beta 157 (300#149)
        _avatar_col = 'u.avatar' if known_hashes is None else 'u.avatar_hash AS avatar_hash'
        # Beta 328 (latencia): amigos + pedidos recebidos fundidos em
        # 1 SELECT com UNION ALL (padrao das Betas 310/311) — antes eram
        # 2 statements sequenciais por abertura/atualizacao da aba
        # Amigos (em producao, cada um e um round-trip Render<->Neon).
        # Cada ramo mantem o proprio ORDER BY/LIMIT de antes, dentro da
        # subconsulta; o ROW_NUMBER() OVER grava a posicao de cada ramo
        # nas MESMAS chaves de ordenacao e o ORDER BY externo
        # (kind, seq) devolve as duas listas na ordem original. As
        # colunas que so um ramo usa voltam NULL no outro e o payload
        # abaixo ignora as do ramo alheio — formato identico ao anterior.
        # Ciclo 8 (varredura P0 Postgres): id/rating/online do ramo
        # pedidos sao NULL em subquery unida a int — CAST BIGINT
        # (username/avatar/active_frame, CAST TEXT); sem tipo o PG
        # resolve p/ text e o UNION recusa, como no Bermuda.
        _avatar_null = ('CAST(NULL AS TEXT) AS avatar' if known_hashes is None
                        else 'CAST(NULL AS TEXT) AS avatar_hash')
        _fused_rows = conn.execute(f"""
            SELECT kind, seq, friend, id, username, display_name, rating, {_avatar_col.split(' AS ')[-1] if ' AS ' in _avatar_col else 'avatar'}, active_banner, active_frame, active_name_effect, online FROM (
                SELECT 0 AS kind, ROW_NUMBER() OVER (ORDER BY friend COLLATE NOCASE ASC) AS seq, friend, id, username, display_name, rating, {_avatar_col.split(' AS ')[-1] if ' AS ' in _avatar_col else 'avatar'}, active_banner, active_frame, active_name_effect, online FROM (
                    SELECT friend, u.id, u.username, u.display_name, u.rating, {_avatar_col}, u.active_banner, u.active_frame, u.active_name_effect,
                           CASE WHEN EXISTS (SELECT 1 FROM user_presence p WHERE CAST(p.username AS TEXT) = CAST(u.username AS TEXT) AND julianday(CAST(p.last_seen_at AS TEXT)) BETWEEN julianday('now', '-{PRESENCE_ONLINE_WINDOW_SECONDS} seconds') AND julianday('now', '+{PRESENCE_FUTURE_TOLERANCE_SECONDS} seconds')) AND NOT (u.presence_invisible IS NOT NULL AND LOWER(TRIM(CAST(u.presence_invisible AS TEXT))) NOT IN ('', '0', '0.0', 'false', 'nao', 'não', 'no')) THEN 1 ELSE 0 END AS online  -- Beta 124: EXISTS, gemea TEXT+BLOB nao duplica; Beta 149 (500#263): invisivel aparece offline (lixo nao-vazio = invisivel, fail-closed)
                    FROM (
                        SELECT DISTINCT CAST(CASE WHEN CAST(fr.sender AS TEXT) = CAST(? AS TEXT) THEN fr.recipient ELSE fr.sender END AS TEXT) as friend
                        FROM friend_requests fr
                        WHERE CAST(fr.status AS TEXT) = 'accepted' AND (CAST(fr.sender AS TEXT) = CAST(? AS TEXT) OR CAST(fr.recipient AS TEXT) = CAST(? AS TEXT))
                    ) JOIN users u ON CAST(u.username AS TEXT) = CAST(friend AS TEXT)
                    ORDER BY friend COLLATE NOCASE ASC
                    LIMIT {FRIENDS_LIST_LIMIT}
                )
            ) UNION ALL SELECT kind, seq, friend, id, username, display_name, rating, {_avatar_null.split(' AS ')[-1]}, active_banner, active_frame, active_name_effect, online FROM (
                SELECT 1 AS kind, ROW_NUMBER() OVER (ORDER BY CAST(created_sort AS TEXT) DESC, sender_sort DESC) AS seq, friend, CAST(NULL AS BIGINT) AS id, CAST(NULL AS TEXT) AS username, display_name, CAST(NULL AS BIGINT) AS rating, {_avatar_null}, active_banner, CAST(NULL AS TEXT) AS active_frame, active_name_effect, CAST(NULL AS BIGINT) AS online FROM (
                    SELECT CAST(fr.sender AS TEXT) AS friend, CAST(fr.created_at AS TEXT) AS created_sort, fr.sender AS sender_sort, u.display_name AS display_name, u.active_banner AS active_banner, u.active_name_effect AS active_name_effect
                    FROM friend_requests fr JOIN users u ON CAST(u.username AS TEXT) = CAST(fr.sender AS TEXT)
                    WHERE CAST(fr.recipient AS TEXT) = CAST(? AS TEXT) AND CAST(fr.status AS TEXT) = 'pending'
                      AND CAST(fr.created_at AS TEXT) BETWEEN datetime('now', '-{FRIEND_REQUEST_TTL_DAYS} days') AND datetime('now', '+{FRIEND_REQUEST_FUTURE_TOLERANCE_DAYS} day')
                    ORDER BY CAST(fr.created_at AS TEXT) DESC, fr.sender DESC LIMIT {FRIEND_INBOX_LIMIT}
                )
            ) ORDER BY kind ASC, seq ASC
        """, (username, username, username, username)).fetchall()
        f_rows = [r for r in _fused_rows if _safe_int(r['kind'], 0) == 0]
        inc_rows = [r for r in _fused_rows if _safe_int(r['kind'], 0) == 1]  # Beta 328: sender vem como 'friend' no ramo fundido
        friends = [_as_text(r['friend']) for r in f_rows]  # Beta 94
        friend_details = []
        # Beta 44: uma consulta só para todos os amigos (antes era 1 SELECT por
        # amigo dentro do loop). A ordem da lista é preservada pelo dicionário.
        if friends:
            by_name = {_as_text(row['username']): row for row in f_rows}  # Beta 94
            _pending_avatar = []  # Beta 306: fase 2 so p/ quem faltou
            for name in friends:
                row = by_name.get(name)
                if row:
                    if known_hashes is None:
                        _fields = _avatar_fields(row['avatar'], None, name)  # Beta 94/157 (300#149)
                    else:
                        _stored = _as_text(row['avatar_hash'])
                        _fields, _needs_blob = _stored_avatar_fields(_stored, known_hashes, name)  # Beta 306
                        if _needs_blob:
                            _pending_avatar.append((len(friend_details), row['id'], name, _stored))
                    friend_details.append({"username": _as_text(row['username']),  # Beta 94
                        "display_name": _as_text(row['display_name']) or _as_text(row['username']),  # Beta 94
                        "rating": _safe_int(row['rating'], FRIEND_RATING_FALLBACK),  # Beta 86
                        **_fields,  # Beta 94/157 (300#149); Beta 306: fase 2 preenche quem faltava
                        # Beta 294: capa/moldura do amigo na lista.
                        "active_banner": _as_text(row['active_banner']),
                        "active_frame": _as_text(row['active_frame']),
                        # Beta 358 (juiz 2): nome colorido do amigo
                        # (so id conhecido; corrompido = nome comum).
                        "active_name_effect": _as_text(
                            row['active_name_effect'])
                        if _as_text(row['active_name_effect'])
                        in NAME_EFFECT_ITEMS else "",
                        "online": bool(_safe_int(row['online'], 0))})  # Beta 90
            _fill_pending_avatars(conn, friend_details, _pending_avatar, known_hashes)  # Beta 306

        # Beta 121: era ASC LIMIT 100 — com mais de 100 pendentes o
        # pedido mais NOVO sumia da lista (e a notificação, DESC 50,
        # mostrava outro conjunto). Agora os dois são DESC LIMIT 50,
        # só dentro da validade de 30 dias, e o teto por destinatário
        # garante que pedido novo sempre caiba na caixa. Os pendentes
        # ja vieram na SELECT fundida acima (Beta 328); o JOIN com
        # users segue caindo remetente apagado (Beta 128, 500#255) e
        # o sender volta na coluna 'friend' do ramo.
        incoming = [_as_text(r['friend']) for r in inc_rows]  # Beta 94
        # Beta 294: pedido recebido com nome/capa atuais (a lista de
        # usernames segue p/ compatibilidade das acoes).
        incoming_details = [{
            "username": _as_text(r['friend']),
            "display_name": _as_text(r['display_name']) or _as_text(r['friend']),
            "active_banner": _as_text(r['active_banner']),
            # Beta 358 (juiz 2): nome colorido de quem pediu.
            "active_name_effect": _as_text(r['active_name_effect'])
            if _as_text(r['active_name_effect'])
            in NAME_EFFECT_ITEMS else "",
        } for r in inc_rows]

    return jsonify({"friends": friends, "friend_details": friend_details,
                    "incoming": incoming, "incoming_details": incoming_details})

@social_bp.route('/friends/active_games', methods=['GET'])
# Beta 70: poll de 15 s do cliente (4/min); o teto só barra martelada.
@rate_limit(max_requests=SOCIAL_READ_RATE_LIMIT, window_seconds=SOCIAL_RATE_WINDOW_SECONDS)
def friend_active_games():
    """Partidas ativas para assistir (PvP e contra bot). Acesso: qualquer logado (espectador
    livre); presenca invisivel e bloqueio escondem a partida da lista.
    """
    username = session.get('username')
    if not username:
        return jsonify({"error": "Não autenticado."}), 401

    with get_db() as conn:
        # Beta 159 (500#142, decisao de Gabriel em 2026-12-11):
        # espectador livre — qualquer pessoa logada descobre e assiste
        # qualquer partida ativa (PvP ou bot), sem exigir amizade.
        # Presenca invisivel segue fora da DESCOBERTA (500#263) e
        # bloqueio em qualquer sentido esconde a partida da lista
        # (quem bloqueou nao quer ver; quem foi bloqueado nao e
        # exposto a ele). O caminho da rota segue o mesmo por
        # compatibilidade com o cliente.
        rows = conn.execute(f"""
            SELECT g.id, g.white_user, g.black_user, g.game_type,
                   g.time_initial, g.time_increment, g.updated_at,
                   white.display_name AS white_display_name,
                   black.display_name AS black_display_name,
                   white.active_banner AS white_banner,
                   black.active_banner AS black_banner,
                   white.active_frame AS white_frame,
                   black.active_frame AS black_frame
            FROM games g
            LEFT JOIN users white ON CAST(white.username AS TEXT) = CAST(g.white_user AS TEXT)  -- Beta 129 (500#256)
            LEFT JOIN users black ON CAST(black.username AS TEXT) = CAST(g.black_user AS TEXT)
            WHERE CAST(g.status AS TEXT) = 'active'
              AND CAST(g.updated_at AS TEXT) <= datetime('now', '+{ACTIVE_GAMES_FUTURE_TOLERANCE_DAYS} day')  -- Beta 124: futuro nao esconde legitima no LIMIT
              AND (CAST(g.game_type AS TEXT) = 'pvp' OR CAST(g.game_type AS TEXT) = 'bot')
              AND NOT EXISTS (
                  SELECT 1 FROM user_blocks ub
                  WHERE (CAST(ub.blocker AS TEXT) = CAST(? AS TEXT)
                         AND CAST(ub.blocked AS TEXT) IN (CAST(g.white_user AS TEXT), CAST(g.black_user AS TEXT)))
                     OR (CAST(ub.blocked AS TEXT) = CAST(? AS TEXT)
                         AND CAST(ub.blocker AS TEXT) IN (CAST(g.white_user AS TEXT), CAST(g.black_user AS TEXT)))
              )
              -- Beta 149 (500#263): amigo invisivel nao aparece jogando
              -- p/ espectador; quem participa da partida segue vendo a
              -- propria (a lista e de descoberta, nao de retorno).
              AND NOT EXISTS (
                  SELECT 1 FROM users iu
                  WHERE CAST(iu.username AS TEXT) IN (CAST(g.white_user AS TEXT), CAST(g.black_user AS TEXT))
                    AND CAST(? AS TEXT) NOT IN (CAST(g.white_user AS TEXT), CAST(g.black_user AS TEXT))
                    AND iu.presence_invisible IS NOT NULL
                    AND LOWER(TRIM(CAST(iu.presence_invisible AS TEXT))) NOT IN ('', '0', '0.0', 'false', 'nao', 'não', 'no')
              )
            ORDER BY CAST(g.updated_at AS TEXT) DESC LIMIT {ACTIVE_GAMES_DISCOVERY_LIMIT}
        """, (username, username, username)).fetchall()  # Beta 159: bloqueio x2 + invisivel

    active_games = [{
        "game_id": row['id'],
        # Beta 129 (500#256): identidade e username; display vai a parte.
        "white_user": _as_text(row['white_user']),
        "black_user": _as_text(row['black_user']),
        "white_display_name": _as_text(row['white_display_name']) or _as_text(row['white_user']),
        "black_display_name": _as_text(row['black_display_name']) or _as_text(row['black_user']),
        # Beta 294: capa dos dois jogadores na lista ao vivo.
        "white_banner": _as_text(row['white_banner']),
        "black_banner": _as_text(row['black_banner']),
        "white_frame": _as_text(row['white_frame']),  # Beta 294
        "black_frame": _as_text(row['black_frame']),
        "game_type": _as_text(row['game_type']),  # Beta 94
        "time_initial": _safe_int(row['time_initial'], ACTIVE_GAMES_TIME_INITIAL_FALLBACK),  # Beta 89: tempo cru vazava texto
        "time_increment": _safe_int(row['time_increment'], ACTIVE_GAMES_TIME_INCREMENT_FALLBACK),
        "updated_at": _as_text(row['updated_at'])  # Beta 94
    } for row in rows]
    return jsonify({"games": active_games})

@social_bp.route('/messages', methods=['GET', 'POST'])
@rate_limit(max_requests=DIRECT_MESSAGE_RATE_LIMIT, window_seconds=SOCIAL_RATE_WINDOW_SECONDS)
def messages():
    """Conversa direta: GET le, POST envia. Acesso: logado, so com amigo confirmado e sem bloqueio
    entre os dois.
    """
    if request.method == 'POST':
        data = _json_dict(request.get_json(silent=True))  # Beta 96: corpo nao-objeto nao e 500
        sender = session.get('username')
        recipient = _text_field(data.get('recipient', '')).strip()
        # Beta 98: conteúdo não-texto é recusado (antes virava "['x']" na conversa).
        if 'content' in data and not isinstance(data.get('content'), str):
            return jsonify({"error": "Mensagem inválida."}), 400
        content = _text_field(data.get('content', '')).strip()
        _sticker_req = 'sticker' in data
        if _sticker_req and content:
            return jsonify({"error": "Adesivo inválido."}), 400
        if is_reserved_sticker_text(content):
            return jsonify({"error": "Mensagem inválida."}), 400
        if len(content) > DIRECT_MESSAGE_MAX_CHARS:  # Beta 129 (500#273): nao truncar em silencio
            return jsonify({"error": "Mensagem inválida."}), 400
        if _message_has_unsafe_chars(content):  # Beta 131 (500#234)
            return jsonify({"error": "Mensagem inválida."}), 400

        if not sender:
            return jsonify({"error": "Não autenticado."}), 401
        if not recipient or (not content and not _sticker_req):
            return jsonify({"error": "Mensagem inválida."}), 400

        with get_db() as conn:
            # Beta 147 (500#265) + 298: a trava do par serializa com
            # o bloqueio — sem ela, conferir amizade/bloqueio e
            # inserir em transacoes separadas deixava a DM furar um
            # bloqueio gravado entre a conferencia e o INSERT.
            recipient = _canonical_username(conn, recipient)  # Beta 128 (500#259)
            _child_block = _child_recipient_response(conn, recipient)
            if _child_block:
                return _child_block
            _lock_social_pair(conn, sender, recipient)  # Beta 298: mesma trava do bloqueio
            if _mod_restriction(conn, sender, ('dm',)):
                return jsonify({"error": _mod_restriction_error(None),
                                "error_code": "moderation_restricted"}), 403
            # Beta 133 (500#247): amizade legada com conta apagada nao
            # recebe mensagem nova (linha orfa sem dono). Beta 147
            # (500#265): bloqueio barra a DM mesmo se uma amizade
            # legada/corrompida sobreviver; mesmo erro de nao-amigo,
            # sem revelar o bloqueio.
            # Beta 311 (latencia): as 3 checagens (conta existe, sao
            # amigos, sem bloqueio) viram 1 UNION ALL rotulado com
            # LIMIT 1 por ramo — mesmos predicados CAST de sempre e
            # as 3 falhas dao o MESMO 403 generico, entao o resultado
            # e identico; a trava do par continua antes, na mesma
            # transacao do INSERT.
            _post_kinds = {row['kind'] for row in conn.execute("""
                SELECT kind FROM (
                    SELECT 'exists' AS kind FROM users
                    WHERE CAST(username AS TEXT) = CAST(? AS TEXT)
                ) UNION ALL SELECT kind FROM (
                    SELECT 'friend' AS kind FROM friend_requests
                    WHERE CAST(status AS TEXT) = 'accepted' AND (
                        (CAST(sender AS TEXT) = CAST(? AS TEXT) AND CAST(recipient AS TEXT) = CAST(? AS TEXT)) OR
                        (CAST(sender AS TEXT) = CAST(? AS TEXT) AND CAST(recipient AS TEXT) = CAST(? AS TEXT)))
                    LIMIT 1
                ) UNION ALL SELECT kind FROM (
                    SELECT 'block' AS kind FROM user_blocks
                    WHERE (CAST(blocker AS TEXT) = CAST(? AS TEXT) AND CAST(blocked AS TEXT) = CAST(? AS TEXT)) OR
                          (CAST(blocker AS TEXT) = CAST(? AS TEXT) AND CAST(blocked AS TEXT) = CAST(? AS TEXT))
                    LIMIT 1
                )
            """, (recipient, sender, recipient, recipient, sender, sender, recipient, recipient, sender)).fetchall()}
            if 'exists' not in _post_kinds or 'friend' not in _post_kinds or 'block' in _post_kinds:
                return jsonify({"error": "Você só pode conversar com amigos confirmados."}), 403
            if _sticker_req:
                content, _sticker_err = resolve_sticker(conn, sender, data)
                if _sticker_err:
                    return jsonify({"error": _sticker_err[0]}), _sticker_err[1]
            conn.execute(
                "INSERT INTO messages (sender, recipient, content) VALUES (?, ?, ?)",
                (sender, recipient, content)
            )
        return jsonify({"success": True})

    user = session.get('username')
    # Ciclo 10 (P0 PG): friend cru com NUL ia p/ o SQL (500 no PG).
    friend = request.args.get('friend', '').replace('\x00', '').strip()
    after_id = parse_bounded_integer(request.args.get('after'), 0, 2_147_483_647) or 0
    if not user:
        return jsonify({"error": "Não autenticado."}), 401
    with get_db() as conn:
        # Beta 310 (latencia): o poll do chat roda a cada 4 s e fazia 5
        # SQL no endpoint (canonico, amizade, bloqueio, mensagens,
        # identidades). Agora as identidades dos dois lados sao lidas
        # primeiro com o nome cru do parametro: no acerto exato (o
        # caminho normal — o cliente manda o username da lista de
        # amigos) essa leitura ja e o nome canonico E o mapa da
        # Beta 294, sem repetir a consulta no fim. Amizade+bloqueio
        # viram 1 UNION ALL rotulado com LIMIT 1 por ramo (mesmos
        # predicados CAST de are_friends/block_between; aqui so
        # importa existe-ou-nao, a direcao do bloqueio nao e usada —
        # o LIMIT por ramo garante que linha duplicada de amizade nao
        # esconda o bloqueio). Sem acerto exato (caixa/acento
        # diferente ou conta inexistente), cai no _canonical_username
        # de sempre e as identidades sao resolvidas no fim.
        _friend_raw = friend
        _dm_ids = {name: {'display_name': name, 'active_banner': '', 'active_frame': ''}
                   for name in {user, _friend_raw} if name}
        _exact_names = set()
        for _id_row in conn.execute(
                "SELECT username, display_name, active_banner, active_frame "
                "FROM users WHERE CAST(username AS TEXT) IN (?, ?)",
                (user, _friend_raw)).fetchall():
            _id_name = _as_text(_id_row['username'])
            if _id_name in _dm_ids:
                _dm_ids[_id_name] = {
                    'display_name': _as_text(_id_row['display_name']) or _id_name,
                    'active_banner': _as_text(_id_row['active_banner']),
                    'active_frame': _as_text(_id_row['active_frame']),
                }
                _exact_names.add(_id_name)
        if _friend_raw in _exact_names:
            friend = _friend_raw  # acerto exato: canonico e o proprio nome
        else:
            friend = _canonical_username(conn, _friend_raw)  # Beta 128 (500#259)
            _dm_ids = None  # resolve de novo no fim, com o nome canonico
        _check_kinds = {row['kind'] for row in conn.execute("""
            SELECT kind FROM (
                SELECT 'friend' AS kind FROM friend_requests
                WHERE CAST(status AS TEXT) = 'accepted' AND (
                    (CAST(sender AS TEXT) = CAST(? AS TEXT) AND CAST(recipient AS TEXT) = CAST(? AS TEXT)) OR
                    (CAST(sender AS TEXT) = CAST(? AS TEXT) AND CAST(recipient AS TEXT) = CAST(? AS TEXT)))
                LIMIT 1
            ) UNION ALL SELECT kind FROM (
                SELECT 'block' AS kind FROM user_blocks
                WHERE (CAST(blocker AS TEXT) = CAST(? AS TEXT) AND CAST(blocked AS TEXT) = CAST(? AS TEXT)) OR
                      (CAST(blocker AS TEXT) = CAST(? AS TEXT) AND CAST(blocked AS TEXT) = CAST(? AS TEXT))
                LIMIT 1
            )
        """, (user, friend, friend, user, user, friend, friend, user)).fetchall()}
        if 'friend' not in _check_kinds or 'block' in _check_kinds:  # Beta 147 (500#265): mesmo 403 generico de nao-amigo/bloqueado
            return jsonify({"error": "Você só pode conversar com amigos confirmados."}), 403
        # Beta 127 (500#257): sem 'after', a tela quer as ULTIMAS 50 (antes
        # vinha o lote mais antigo e mensagem nova nunca aparecia depois
        # da 50a). Com 'after', segue a pagina crescente a partir do id.
        if after_id:
            rows = conn.execute(f"""
                SELECT id, sender, content, sent_at, edited_at FROM messages
                WHERE ((CAST(sender AS TEXT) = CAST(? AS TEXT) AND CAST(recipient AS TEXT) = CAST(? AS TEXT)) OR (CAST(sender AS TEXT) = CAST(? AS TEXT) AND CAST(recipient AS TEXT) = CAST(? AS TEXT))) AND COALESCE(CAST(moderation_state AS TEXT), '') = '' AND CAST(id AS INTEGER) > ?
                ORDER BY CAST(id AS INTEGER) ASC LIMIT {DIRECT_MESSAGE_PAGE_LIMIT}
            """, (user, friend, friend, user, after_id)).fetchall()
        else:
            rows = conn.execute(f"""
                SELECT id, sender, content, sent_at, edited_at FROM (
                    SELECT id, sender, content, sent_at, edited_at FROM messages
                    WHERE ((CAST(sender AS TEXT) = CAST(? AS TEXT) AND CAST(recipient AS TEXT) = CAST(? AS TEXT)) OR (CAST(sender AS TEXT) = CAST(? AS TEXT) AND CAST(recipient AS TEXT) = CAST(? AS TEXT))) AND COALESCE(CAST(moderation_state AS TEXT), '') = ''
                    ORDER BY CAST(id AS INTEGER) DESC LIMIT {DIRECT_MESSAGE_PAGE_LIMIT}
                ) ORDER BY CAST(id AS INTEGER) ASC
            """, (user, friend, friend, user)).fetchall()
        # Beta 294: remetente com nome atual (a comparacao de "sou
        # eu" segue no username) e capa do amigo p/ o cabecalho.
        # Beta 310: no acerto exato o mapa ja veio da leitura inicial.
        if _dm_ids is None:
            _dm_ids = player_identities(conn, [user, friend])
        messages_list = [{"id": r['id'], "sender": _as_text(r['sender']),
                          "sender_display_name": display_name_of(_dm_ids, r['sender']),
                          "content": _as_text(r['content']), "sent_at": _as_text(r['sent_at']), "edited_at": _as_text(r['edited_at']) or None} for r in rows]  # Beta 94; Beta 146 (500#258): edited_at anuncia edicao

    _dm_payload = {"messages": messages_list,
                   "friend_display_name": display_name_of(_dm_ids, friend),
                   "friend_banner": banner_of(_dm_ids, friend),
                   "friend_frame": frame_of(_dm_ids, friend)}  # Beta 294
    # Ciclo 15 (latencia): assinatura opt-in do poll ocioso. O
    # cliente manda ?sig=<assinatura da ultima resposta cheia>;
    # igual a atual, responde so {"unchanged": true} (~20 B em
    # vez das ultimas 50 a cada 4 s). A assinatura e do SERVIDOR
    # sobre o payload inteiro que iria na resposta (id, sender,
    # display, content, sent_at, edited_at das 50 + nome/capa/
    # moldura do amigo): editar/excluir/renomear/trocar capa
    # muda a assinatura e a resposta cheia volta — nada some da
    # tela. Sem ?sig, payload identico ao de sempre (sem campo
    # novo); com ?sig divergente/invalida, payload cheio + sig
    # nova p/ o cliente guardar. Amizade/bloqueio ja foram
    # conferidos acima: unchanged nunca pula o 403.
    if 'sig' in request.args:
        _dm_sig = hashlib.sha256(json.dumps(
            _dm_payload, sort_keys=True, ensure_ascii=False,
            separators=(',', ':'), default=str).encode('utf-8')
        ).hexdigest()[:DIRECT_MESSAGE_SIG_HEX_CHARS]
        if request.args.get('sig') == _dm_sig:
            return jsonify({"unchanged": True})
        _dm_payload["sig"] = _dm_sig
    return jsonify(_dm_payload)

@social_bp.route('/messages/<int:message_id>/delete', methods=['POST'])
@rate_limit(max_requests=DIRECT_MESSAGE_ACTION_RATE_LIMIT, window_seconds=SOCIAL_RATE_WINDOW_SECONDS)  # Beta 141: mesmo limite do delete de mensagem de clube
def delete_direct_message(message_id):
    """Beta 141 (500#258, parcial): apaga mensagem direta do próprio autor.

    Hard delete como no clube. Só o autor da sessão apaga (destinatário
    não apaga a conversa do outro); mensagem alheia e inexistente dão o
    mesmo 404, sem revelar se o id existe. O DELETE com o autor na
    condição é a reivindicação atômica: corrida de dois deletes só
    apaga uma vez, o segundo cai no 404. CAST casa sender em BLOB.
    O botão na tela é outra frente; a rota funciona sozinha.

    Acesso: logado autor da mensagem (alheia e inexistente dao o mesmo 404).
    """
    username = session.get('username')
    if not isinstance(username, str) or not username:
        return jsonify({"error": "Não autenticado."}), 401
    if not _id_in_range(message_id):
        return jsonify({"error": "Mensagem não encontrada."}), 404
    with get_db() as conn:
        deleted = conn.execute(
            "DELETE FROM messages WHERE id = ? "
            "AND CAST(sender AS TEXT) = CAST(? AS TEXT)",
            (message_id, username))
        if deleted.rowcount != 1:
            return jsonify({"error": "Mensagem não encontrada."}), 404
    return jsonify({"success": True})

@social_bp.route('/messages/<int:message_id>/edit', methods=['POST'])
@rate_limit(max_requests=DIRECT_MESSAGE_ACTION_RATE_LIMIT, window_seconds=SOCIAL_RATE_WINDOW_SECONDS)
def edit_direct_message(message_id):
    """Beta 146 (500#258): edita mensagem direta do proprio autor.

    Mesmas regras do envio (texto, 1-500, sem bidi/zero-width) e o
    mesmo 404 indistinto do delete p/ mensagem alheia/inexistente.
    edited_at fica gravado e vai no GET: editar nao reescreve a
    conversa em silencio. Editar p/ o mesmo texto e no-op (nao
    marca edited_at). O UPDATE com autor na condicao e atomico:
    delete concorrente faz rowcount 0 e vira 404, sem ressuscitar.
    Botao na tela e outra frente; a rota funciona sozinha.

    Acesso: logado autor da mensagem (alheia e inexistente dao o mesmo 404).
    """
    username = session.get('username')
    if not isinstance(username, str) or not username:
        return jsonify({"error": "Não autenticado."}), 401
    if not _id_in_range(message_id):
        return jsonify({"error": "Mensagem não encontrada."}), 404
    data = _json_dict(request.get_json(silent=True))
    if not isinstance(data.get('content'), str):
        return jsonify({"error": "Mensagem inválida."}), 400
    content = _text_field(data.get('content')).strip()
    if not content or len(content) > DIRECT_MESSAGE_MAX_CHARS or _message_has_unsafe_chars(content) or is_reserved_sticker_text(content):
        return jsonify({"error": "Mensagem inválida."}), 400
    with get_db() as conn:
        row = conn.execute(
            "SELECT content FROM messages WHERE id = ? "
            "AND CAST(sender AS TEXT) = CAST(? AS TEXT)",
            (message_id, username)).fetchone()
        if not row:
            return jsonify({"error": "Mensagem não encontrada."}), 404
        if parse_sticker_token(_as_text(row['content'])):
            return jsonify({"error": "Adesivo não pode ser editado."}), 400
        if _as_text(row['content']) == content:
            return jsonify({"success": True, "edited": False})
        updated = conn.execute(
            "UPDATE messages SET content = ?, edited_at = CURRENT_TIMESTAMP "
            "WHERE id = ? AND CAST(sender AS TEXT) = CAST(? AS TEXT)",
            (content, message_id, username))
        if updated.rowcount != 1:
            return jsonify({"error": "Mensagem não encontrada."}), 404
    return jsonify({"success": True, "edited": True})

@social_bp.route('/messages/<int:message_id>/report', methods=['POST'])
@rate_limit(max_requests=DIRECT_MESSAGE_REPORT_RATE_LIMIT, window_seconds=SOCIAL_RATE_WINDOW_SECONDS)
def report_direct_message(message_id):
    """Beta 146 (500#258): denuncia mensagem direta recebida.

    So o destinatario denuncia (autor denunciando a propria e
    terceiro de fora recebem o mesmo 404 de inexistente). A denuncia
    guarda snapshot do conteudo: o autor apagar/editar depois nao
    apaga a prova. Uma denuncia por pessoa/mensagem (repetir e
    sucesso idempotente, sem duplicar a fila). Motivo opcional,
    texto curto com as mesmas regras anti-bidi do chat.

    Acesso: logado destinatario da mensagem recebida.
    """
    username = session.get('username')
    if not isinstance(username, str) or not username:
        return jsonify({"error": "Não autenticado."}), 401
    if not _id_in_range(message_id):
        return jsonify({"error": "Mensagem não encontrada."}), 404
    data = _json_dict(request.get_json(silent=True))
    if 'reason' in data and not isinstance(data.get('reason'), str):
        return jsonify({"error": "Mensagem inválida."}), 400
    reason = _text_field(data.get('reason') or '').strip()
    if len(reason) > DIRECT_MESSAGE_REPORT_REASON_MAX_CHARS or _message_has_unsafe_chars(reason):
        return jsonify({"error": "Mensagem inválida."}), 400
    with get_db() as conn:
        row = conn.execute(
            "SELECT sender, content FROM messages WHERE id = ? "
            "AND CAST(recipient AS TEXT) = CAST(? AS TEXT) "
            "AND CAST(sender AS TEXT) != CAST(? AS TEXT)",
            (message_id, username, username)).fetchone()
        if not row:
            return jsonify({"error": "Mensagem não encontrada."}), 404
        # NOT EXISTS via CAST: denuncia gemea em BLOB nao duplica
        # (mesmo padrao das missoes, Beta 119).
        inserted = conn.execute(
            "INSERT INTO message_reports "
            "(message_id, reporter, reported_user, content_snapshot, reason) "
            "SELECT ?, ?, ?, ?, ? WHERE NOT EXISTS "
            "(SELECT 1 FROM message_reports "
            "WHERE CAST(message_id AS INTEGER) = CAST(? AS INTEGER) "
            "AND CAST(reporter AS TEXT) = CAST(? AS TEXT))",
            (message_id, username, _as_text(row['sender']),
             _as_text(row['content'])[:DIRECT_MESSAGE_MAX_CHARS], reason,
             message_id, username))
        # (C) alias: a fila nova e a oficial; categoria opcional.
        _category = _text_field(data.get('category')).strip() or 'other'
        if _category not in ('child_safety', 'sexual', 'harassment',
                             'hate', 'threat', 'doxxing', 'spam',
                             'cheating', 'account_sale',
                             'impersonation', 'other'):
            _category = 'other'
        _existing = conn.execute(
            "SELECT protocol FROM moderation_reports WHERE "
            "CAST(reporter AS TEXT) = ? AND CAST(target_type AS TEXT) = 'dm' "
            "AND CAST(target_id AS TEXT) = ? AND CAST(status AS TEXT) "
            "IN ('pending', 'triaged') ORDER BY id DESC LIMIT 1",
            (username, str(message_id))).fetchone()
        if _existing:
            _protocol = _as_text(_existing['protocol'])
        else:
            _protocol = _mod_protocol()
            _priority, _sla = _mod_priority(_category)
            _now = int(time.time())
            conn.execute(
                "INSERT INTO moderation_reports (protocol, reporter, "
                "reported_user, target_type, target_id, category, "
                "detail, snapshot, priority, status, due_at, created_at) "
                "VALUES (?, ?, ?, 'dm', ?, ?, ?, ?, ?, 'pending', ?, ?)",
                (_protocol, username, _as_text(row['sender']),
                 str(message_id), _category, reason,
                 _as_text(row['content'])[:1000], _priority,
                 _now + _sla, _now))
    return jsonify({"success": True,
                    "already_reported": inserted.rowcount != 1,
                    "protocol": _protocol})

@social_bp.route('/admin/message-reports', methods=['GET'])
@rate_limit(max_requests=MESSAGE_REPORTS_QUEUE_RATE_LIMIT, window_seconds=SOCIAL_RATE_WINDOW_SECONDS)
def admin_message_reports():
    """Beta 146 (500#258): fila de denuncias, so p/ admin.

    Sem isto a denuncia era gravada e ninguem lia. Nao-admin (e
    anonimo) recebe o mesmo 404 de rota inexistente, sem oraculo.
    Mais recentes primeiro, teto de 100 por leitura.

    Acesso: somente admin (logado nao-admin recebe 404; anonimo, 401 da guarda global).
    """
    username = session.get('username')
    if not isinstance(username, str) or not username:
        return jsonify({"error": "Mensagem não encontrada."}), 404
    with get_db() as conn:
        if not is_user_admin(username, conn):
            return jsonify({"error": "Mensagem não encontrada."}), 404
        rows = conn.execute(
            "SELECT id, message_id, reporter, reported_user, "
            "content_snapshot, reason, created_at FROM message_reports "
            f"ORDER BY CAST(id AS INTEGER) DESC LIMIT {MESSAGE_REPORTS_QUEUE_LIMIT}").fetchall()
    return jsonify({"reports": [{
        "id": r['id'], "message_id": r['message_id'],
        "reporter": _as_text(r['reporter']),
        "reported_user": _as_text(r['reported_user']),
        "content_snapshot": _as_text(r['content_snapshot']),
        "reason": _as_text(r['reason']),
        "created_at": _as_text(r['created_at']),
    } for r in rows]})

# --- SISTEMA DE CLUBES ---
@social_bp.route('/clubs/list', methods=['GET'])
@rate_limit(max_requests=CLUB_READ_RATE_LIMIT, window_seconds=SOCIAL_RATE_WINDOW_SECONDS)
def clubs_list():
    """Lista e busca clubes com ordenacao. Acesso: logado; dados de clube privado ficam ocultos
    para nao-membro.
    """
    username = session.get('username') or ''
    # Ciclo 10 (P0 PG): q cru com NUL ia p/ o LIKE e o PostgreSQL
    # recusava a string (500); tira o NUL como o text_field faz.
    # Ciclo 15: mesmo teto de 40 da busca de jogadores/ranking
    # (de carona — aqui o termo gigante so custava varredura).
    query = request.args.get('q', '').replace('\x00', '').strip().lower()[:40]
    sort = request.args.get('sort', '')
    # Ciclo 13 (payload): fields=id_name opt-in (declarar guerra
    # so usa id/nome) — mesmo conjunto/ordem/limite da lista, so
    # projeta campos; sem o parametro, payload de sempre.
    _id_name = request.args.get('fields') == 'id_name'

    with get_db() as conn:
        # Beta 72: recomendados ordena no SQL antes do LIMIT (antes ordenava
        # só os 50 primeiros por tamanho, escondendo clubes mais adequados)
        # e a busca escapa % _ \\ do LIKE; NULLs viram 0 via COALESCE.
        # Beta 324 (latencia): rating do recomendado fundido na ORDER BY
        # via subquery escalar (antes era um SELECT separado de users a
        # cada chamada recommended). Mesmo CAST/COALESCE de antes, com
        # o teto do _safe_int refeito no SQL (magnitude >10^15 volta ao
        # fallback, como o _safe_int fazia com o valor ja castado);
        # sem linha de usuario (corrida apos o guard de sessao), a
        # subquery vem NULL e os dois primeiros termos viram constantes,
        # caindo na ordenacao padrao de antes.
        _rating_sql = (f"(SELECT CASE WHEN COALESCE(CAST(rating AS INTEGER), {CLUB_RATING_FALLBACK}) > 1000000000000000 "
                       f"OR COALESCE(CAST(rating AS INTEGER), {CLUB_RATING_FALLBACK}) < -1000000000000000 "
                       f"THEN {CLUB_RATING_FALLBACK} ELSE COALESCE(CAST(rating AS INTEGER), {CLUB_RATING_FALLBACK}) END "
                       "FROM users WHERE CAST(username AS TEXT) = CAST(? AS TEXT) LIMIT 1)") if username else None
        # Beta 323 (latencia): "sou membro?" fundido na SELECT principal
        # via EXISTS (antes era um SELECT separado de club_members a
        # cada chamada; mesmo predicado CAST de username de antes).
        # Ciclo 9 P1: CAST(... AS INTEGER) — no PG o EXISTS projeta
        # boolean e o _safe_int rejeita bool por desenho, entao
        # is_member era sempre false e clube privado aparecia como
        # cartao de visita ate p/ membro. SQLite ja devolvia 1/0.
        _mine_sql = ("CAST(EXISTS(SELECT 1 FROM club_members cm "
                     "WHERE CAST(cm.username AS TEXT) = CAST(? AS TEXT) "
                     "AND cm.club_id = clubs.id) AS INTEGER) AS is_mine, ") if username else "0 AS is_mine, "
        select = ("SELECT id, name FROM clubs" if _id_name else f"""
            SELECT {_mine_sql}id, name, description, leader, badge_id, privacy,
                   COALESCE(CAST(min_rating AS INTEGER), 0) AS min_rating,
                   COALESCE(CAST(member_count AS INTEGER), 0) AS member_count, created_at,
                   COALESCE(xp, 0) AS xp, COALESCE(trophies, 0) AS trophies,
                   tag, slogan, recruiting_open
            FROM clubs
        """)
        where, params = '', ([username] if username and not _id_name else [])  # Beta 323: ? do EXISTS vem antes do WHERE na ordem posicional
        if query:
            pattern = '%' + _like_escape(query) + '%'
            where = " WHERE LOWER(name) LIKE ? ESCAPE '\\' OR LOWER(COALESCE(tag, '')) LIKE ? ESCAPE '\\'"
            params = params + [pattern, pattern]
        if sort == 'recommended' and username:
            order = (f" ORDER BY CASE WHEN {_rating_sql} IS NULL THEN 0 ELSE COALESCE(CAST(recruiting_open AS INTEGER), 0) END DESC,"  # Beta 91: texto 'abc' ordenava acima de 1 aberto
                     f" CASE WHEN {_rating_sql} IS NULL THEN 0 ELSE ABS(COALESCE(CAST(min_rating AS INTEGER), 0) - {_rating_sql}) END ASC,"  # Beta 88: CAST como no B5
                     f" COALESCE(CAST(member_count AS INTEGER), 0) DESC, id ASC LIMIT {CLUB_LIST_LIMIT}")
            params = params + [username, username, username]  # Beta 324: ?s das 3 subqueries da ORDER BY, apos os ? do WHERE
        elif sort == 'ranking':
            order = (" ORDER BY COALESCE(CAST(trophies AS INTEGER), 0) DESC, COALESCE(CAST(xp AS INTEGER), 0) DESC,"  # Beta 87 (B5)
                     f" COALESCE(CAST(member_count AS INTEGER), 0) DESC, id ASC LIMIT {CLUB_LIST_LIMIT}")  # Beta 88: member_count também com CAST
        else:
            order = f" ORDER BY COALESCE(CAST(member_count AS INTEGER), 0) DESC, id ASC LIMIT {CLUB_LIST_LIMIT}"  # Beta 88
        rows = conn.execute(select + where + order, params).fetchall()

        # Beta 294: lider com nome/capa atuais (clube oculto segue
        # sem revelar nada, como o leader ja era zerado).
        _leader_ids = ({} if _id_name else
                       player_identities(conn, [r['leader'] for r in rows]))

    if _id_name:
        return jsonify({"success": True, "clubs": [
            {"id": r['id'], "name": _as_text(r['name'])}
            for r in rows]})
    clubs = []
    for r in rows:
        cid = r['id']
        badge_id = r['badge_id']
        # Beta 106 (300#76): badge_id em BLOB (b'2') não casava a chave int
        # do dicionário — o payload devolvia badge_id 2 mas o nome/ícone do
        # brasão 1. O _safe_int já saneava o payload; a busca usa o saneado.
        badge_info = CLAN_BADGES.get(_safe_int(badge_id, CLUB_BADGE_ID_DEFAULT), CLAN_BADGES[CLUB_BADGE_ID_DEFAULT])
        # Beta 134 (500#228): clube nao-publico para quem nao e
        # membro mostra so o cartao de visita (nome, brasao,
        # privacidade, has_password, member_count). Descricao,
        # lider, tag, slogan e numeros internos (xp/trofeus/
        # pontos, e nivel/divisao derivados) zeram — antes a lista
        # vazava o conteudo que o detalhe ja protegia com 403.
        # Privacy corrompida conta como nao-publica (fail-closed).
        _hidden = _as_text(r['privacy']) != 'public' and not _safe_int(r['is_mine'], 0)  # Beta 323: EXISTS fundido substitui o conjunto de clubes do usuario
        clubs.append({
            "id": cid,
            "name": _as_text(r['name']),  # Beta 93: BLOB derrubava a lista com 500
            "description": "" if _hidden else _as_text(r['description']),  # Beta 93/134
            "leader": "" if _hidden else _as_text(r['leader']),  # Beta 93/134
            "leader_display_name": "" if _hidden else display_name_of(_leader_ids, r['leader']),  # Beta 294
            "leader_banner": "" if _hidden else banner_of(_leader_ids, r['leader']),  # Beta 294
            "badge_id": _safe_int(badge_id, CLUB_BADGE_ID_DEFAULT),  # Beta 91: texto/BLOB não vaza cru
            "badge_name": badge_info["name"],
            "privacy": _as_text(r['privacy']),  # Beta 93
            "has_password": _as_text(r['privacy']) == 'private_password',  # Beta 94: BLOB comparava errado
            "min_rating": _safe_int(r['min_rating'], 0),  # Beta 88: texto podre não vaza como string
            "member_count": _safe_int(r['member_count'], 0),  # Beta 88: idem (a Beta 87 B5 castou só trophies/xp)
            "is_member": bool(_safe_int(r['is_mine'], 0)),  # Beta 323: idem
            "is_leader": not _hidden and _as_text(r['leader']) == username,  # Beta 106 (300#105); Beta 134: lider oculto nao se revela
            "xp": 0 if _hidden else _safe_int(r['xp'], 0), "level": _club_level(0 if _hidden else r['xp']),  # Beta 80/134
            "trophies": 0 if _hidden else _safe_int(r['trophies'], 0), "division": _club_division(0 if _hidden else r['trophies']),  # Beta 80/134
            "tag": "" if _hidden else _as_text(r['tag']), "slogan": "" if _hidden else _as_text(r['slogan']),  # Beta 93/134
            "recruiting_open": bool(_safe_int(r['recruiting_open'], 0)),  # Beta 90
            "points": 0 if _hidden else _safe_int(r['trophies'], 0) * CLUB_RANKING_POINTS_PER_TROPHY + _safe_int(r['xp'], 0) // CLUB_RANKING_XP_PER_POINT + _safe_int(r['member_count'], 0),  # Beta 80/134
        })
    return jsonify({"success": True, "clubs": clubs})

@social_bp.route('/clubs/create', methods=['POST'])
@rate_limit(max_requests=CLUB_CREATE_RATE_LIMIT, window_seconds=SOCIAL_RATE_WINDOW_SECONDS)
def clubs_create():
    """Cria clube cobrando o custo em moedas e vira lider. Acesso: logado."""
    data = _json_dict(request.get_json(silent=True))  # Beta 96: corpo nao-objeto nao e 500
    username = session.get('username') or ''
    if not username:
        return jsonify({"error": "Faça login para criar um clube."}), 401

    # Beta 98: textos não-texto são recusados (nome/descrição virariam repr).
    if any(not isinstance(data.get(f), str) for f in ('name', 'description', 'password') if f in data):
        return jsonify({"error": "Dados inválidos."}), 400
    # NFC: nome decomposto é o mesmo nome (idem ao perfil/cadastro).
    name = unicodedata.normalize('NFC', _text_field(data.get('name', '')).strip())
    description = _text_field(data.get('description', '')).strip()[:CLUB_DESCRIPTION_MAX_CHARS]
    badge_id = parse_bounded_integer(data.get('badge_id', CLUB_BADGE_ID_DEFAULT), CLUB_BADGE_ID_MIN, CLUB_BADGE_ID_MAX)
    if badge_id is None:
        return jsonify({"error": "Brasão inválido."}), 400
    privacy = data.get('privacy', 'public')
    if privacy not in ('public', 'private_password', 'private_approval'):
        # Beta 95: privacy inválida virava 'public' em silêncio — quem
        # queria clube privado expunha o clube por erro de digitação.
        return jsonify({"error": "Privacidade inválida."}), 400
    password = _text_field(data.get('password', '')).strip()  # Beta 98: não-texto vira '' (recusado abaixo se privado)
    min_rating = parse_bounded_integer(data.get('min_rating', 0), 0, CLUB_ENTRY_MIN_RATING_MAX)
    if min_rating is None:
        return jsonify({"error": "Rating mínimo inválido."}), 400

    # Beta 120: invisível/variation selector/zalgo não entra no nome,
    # e homóglifo de reservado ('аdmin', 'ｃａｐｙｂａｒａ') também não.
    if not name or len(name) < CLUB_NAME_MIN_CHARS or len(name) > CLUB_NAME_MAX_CHARS or any(ord(char) < 32 for char in name) or name_has_unsafe_chars(name):
        return jsonify({"error": "Nome do clube deve ter entre 3 e 30 caracteres."}), 400
    # Ciclo 11: is_reserved_name (equipe + composto), nao so o
    # conjunto exato — 'Suporte Oficial'/'Equipe Capybara' tambem.
    if is_reserved_name(name):
        return jsonify({"error": "Esse nome de clube não pode ser usado."}), 400
    # Ciclo 11 (P3): descricao exibida a terceiros sem bidi/Cf.
    if _message_has_unsafe_chars(description):
        return jsonify({"error": "Dados inválidos."}), 400
    if privacy == 'private_password' and not (CLUB_PASSWORD_NEW_MIN_CHARS <= len(password) <= CLUB_PASSWORD_MAX_CHARS):
        # Beta 289 (500#224): mensagem ja traduzida + error_code e
        # limites estruturados p/ o cliente montar a frase exata.
        return jsonify({"error": "Dados inválidos.",
                        "error_code": "club_password_length",
                        "min_length": CLUB_PASSWORD_NEW_MIN_CHARS,
                        "max_length": CLUB_PASSWORD_MAX_CHARS}), 400

    password_hash = generate_password_hash(password, method=PASSWORD_HASH_METHOD) if privacy == 'private_password' and password else None

    with get_db() as conn:
        conn.execute("BEGIN IMMEDIATE")
        u_row = conn.execute("SELECT COALESCE(coins, 0) AS coins FROM users WHERE CAST(username AS TEXT) = CAST(? AS TEXT)", (username,)).fetchone()
        if not u_row:
            return jsonify({"error": "Conta não encontrada."}), 404
        # Beta 140 (500#266): teto de clubes fundados, conferido
        # dentro do BEGIN IMMEDIATE e ANTES do debito de 600 —
        # fundacao barrada nao cobra nada. CAST casa founder em
        # BLOB; quem ja fundou mais (legado) mantem os clubes.
        _founded = conn.execute(
            "SELECT COUNT(*) AS n FROM clubs "
            "WHERE CAST(founder AS TEXT) = CAST(? AS TEXT)",
            (username,)).fetchone()['n']
        if _safe_int(_founded) >= CLUB_MAX_FOUNDED:
            return jsonify({"error": "Você já fundou o limite de 5 clubes."}), 409
        # Beta 140 (500#266): fundar tambem e participar — sem isto,
        # quem ja esta em 20 clubes fundava o 21o e furava o teto.
        _parts = conn.execute(
            "SELECT COUNT(DISTINCT CAST(club_id AS TEXT)) AS n "
            "FROM club_members WHERE CAST(username AS TEXT) = CAST(? AS TEXT)",
            (username,)).fetchone()['n']
        if _safe_int(_parts) >= CLUB_MAX_PARTICIPATIONS:
            return jsonify({"error": CLUB_SINGLE_MESSAGE,
                            "error_code": "club_single"}), 409
        # LOWER() do SQLite só dobra ASCII ('Clube É' e 'CLUBE É' ou a
        # forma decomposta coexistiam); NFC+casefold em Python, como no
        # cadastro/perfil. Já dentro do BEGIN IMMEDIATE, sem corrida.
        # Beta 120: esqueleto confusável — clube homóglifo de outro
        # ('Clube А' cirílico vs 'Clube A') também colide.
        wanted_club = confusable_skeleton(name)
        # Ciclo 11 (latencia): candidatos pelo indice de esqueleto
        # + fallback das linhas NULL (backfill/escritor externo),
        # reverificando o predicado original so neles — mesmo
        # booleano da varredura inteira, sem segurar o BEGIN
        # IMMEDIATE varrendo todos os clubes (69 ms a 20 mil).
        if any(confusable_skeleton(_as_text(r['name'])) == wanted_club
               for r in conn.execute(
                   "SELECT name FROM clubs "
                   "WHERE name_skeleton = ? OR name_skeleton IS NULL",
                   (wanted_club,))):
            return jsonify({"error": "Já existe um clube com esse nome."}), 409
        coins = _safe_int(u_row['coins'], 0)  # Beta 80: coins em texto não trava a fundação
        if coins < CLUB_CREATE_COST_COINS:
            return jsonify({"error": "Saldo insuficiente: criar um clube custa 600 Camarcoins. Junte Camarcoins em missões e partidas e tente de novo."}), 400
        try:
            debit = conn.execute(f"UPDATE users SET coins = COALESCE(coins, 0) - {CLUB_CREATE_COST_COINS} WHERE CAST(username AS TEXT) = CAST(? AS TEXT) AND COALESCE(coins, 0) >= {CLUB_CREATE_COST_COINS}", (username,))
            if debit.rowcount != 1:
                return jsonify({"error": "Saldo insuficiente: criar um clube custa 600 Camarcoins. Junte Camarcoins em missões e partidas e tente de novo."}), 400
            cursor = conn.cursor()
            cursor.execute("""
                INSERT INTO clubs (name, description, leader, badge_id, privacy, password_hash, min_rating, member_count, founder, invite_code, invite_code_created_at, invite_code_uses, name_skeleton, tag_skeleton)
                VALUES (?, ?, ?, ?, ?, ?, ?, 1, ?, ?, ?, 0, ?, '')
            """, (name, description, username, badge_id, privacy, password_hash, min_rating,
                  username, _club_new_invite_code(conn), _club_now_text(),
                  wanted_club))  # Beta 160 (500#225); Ciclo 11: tag nasce '' -> esqueleto ''
            club_id = cursor.lastrowid
            conn.execute("""
                INSERT INTO club_members (club_id, username, role) VALUES (?, ?, 'leader')
            """, (club_id, username))
            _club_event(conn, club_id, username, 'founded', name)
            _fresh = conn.execute("SELECT coins FROM users WHERE CAST(username AS TEXT) = CAST(? AS TEXT)", (username,)).fetchone()
            coins = _safe_int(_fresh['coins'], 0) + CLUB_CREATE_COST_COINS if _fresh else coins  # Beta 129 (500#252)
            _record_ledger(conn, username, 'camarcoins',
                           -CLUB_CREATE_COST_COINS,
                           coins - CLUB_CREATE_COST_COINS,
                           'club_create', 'club', club_id,
                           detail='Fundação de clube')
        except IntegrityError:
            # Beta 116 (#78/S3): só violação de integridade (nome único)
            # é 409; erro de banco (disco, trava, conexão) sobe como 500
            # em vez de fingir nome duplicado e esconder a falha real.
            conn.rollback()
            return jsonify({"error": "Já existe um clube com esse nome."}), 409

    return jsonify({"success": True, "club_id": club_id, "coins_remaining": coins - CLUB_CREATE_COST_COINS, "message": "Clube fundado com sucesso!"})

@social_bp.route('/clubs/join', methods=['POST'])
# Beta 134 (500#223): by_ip — trocar de conta nao zera o teto de
# tentativas de senha de clube vindas do mesmo IP.
@rate_limit(max_requests=CLUB_JOIN_RATE_LIMIT, window_seconds=SOCIAL_RATE_WINDOW_SECONDS, by_ip=True)
def clubs_join():
    """Entra num clube ou pede aprovacao, conforme a privacidade. Acesso: logado, respeitando senha
    do clube, rating minimo, ban e limite de membros.
    """
    data = _json_dict(request.get_json(silent=True))  # Beta 96: corpo nao-objeto nao e 500
    username = session.get('username') or ''
    club_id = parse_bounded_integer(data.get('club_id'), 1, 2_147_483_647)
    password = _text_field(data.get('password', '')).strip()  # Beta 98: não-texto vira '' e falha na senha como antes

    if not username or club_id is None:
        return jsonify({"error": "Dados inválidos."}), 400

    with get_db() as conn:
        conn.execute("BEGIN IMMEDIATE")
        u_row = conn.execute(f"SELECT COALESCE(rating, {CLUB_RATING_FALLBACK}) AS rating FROM users WHERE CAST(username AS TEXT) = CAST(? AS TEXT)", (username,)).fetchone()
        if not u_row:
            return jsonify({"error": "Usuário não encontrado."}), 404
        user_rating = _safe_int(u_row['rating'], CLUB_RATING_FALLBACK)  # Beta 80

        c_row = conn.execute(f"SELECT {_CLUB_ROW_COLUMNS} FROM clubs WHERE id = ?", (club_id,)).fetchone()
        if not c_row:
            return jsonify({"error": "Clube não encontrado."}), 404
        # Fail-closed: privacy fora do conjunto conhecido (dado legado/
        # corrompido, ex.: 'private') não é entrada direta — antes caía
        # no INSERT de membro, enquanto o detalhe já tratava como privado.
        if _as_text(c_row['privacy']) not in ('public', 'private_password', 'private_approval'):
            return jsonify({"error": "Este clube é privado. Entre nele para ver membros, mensagens e desafios."}), 403

        min_r = _safe_int(c_row['min_rating'], 0)  # Beta 72/80: NULL/texto não quebra a comparação
        if user_rating < min_r:
            return jsonify({"error": f"Rating mínimo de {min_r} necessário (seu rating: {user_rating})."}), 403

        # Beta 129 (500#268): ban/fechado/cheio/rating ANTES da senha
        # — quem nao pode entrar nao testa a senha do clube (oraculo)
        # nem paga scrypt a toa.
        # Beta 71: ban, recrutamento fechado e limite de membros valem para
        # qualquer entrada (o rating mínimo já foi conferido acima).
        join_error = _club_can_join(conn, c_row, username)
        if join_error:
            return join_error
        if _as_text(c_row['privacy']) == 'private_password':  # Beta 94: BLOB pulava a senha do clube
            # Beta 134 (500#223): lockout por IP+clube apos falhas
            # repetidas — conferido depois de ban/fechado/cheio/
            # rating (500#268) e antes do scrypt. Minimo de 4 da
            # senha do clube segue como esta; quem protege a senha
            # curta e este teto de falhas.
            _join_key = _club_join_failure_key(f"club:{club_id}")
            _locked = _club_join_lockout_response(_join_key)
            if _locked:
                return _locked
            if len(password) > CLUB_PASSWORD_MAX_CHARS:  # Beta 97: teto antes do scrypt (custo por tentativa)
                club_join_failures.record(_join_key)
                return jsonify({"error": "Senha do clube incorreta."}), 403
            pwd_hash = c_row['password_hash']
            if isinstance(pwd_hash, bytes):  # Beta 92: BLOB decodifica em vez de 500 no join
                pwd_hash = pwd_hash.decode('utf-8', 'replace')
            if not pwd_hash or not pwd_hash.startswith(('pbkdf2:', 'scrypt:')) or not verify_password(pwd_hash, password)[0]:  # Beta 129 (500#5)
                club_join_failures.record(_join_key)  # Beta 134 (500#223)
                return jsonify({"error": "Senha do clube incorreta."}), 403
            club_join_failures.clear(_join_key)  # Beta 134: acerto zera as falhas

        if _as_text(c_row['privacy']) == 'private_approval':  # Beta 94
            # Beta 121: cooldown de 24 h após recusa da liderança — a
            # recusa grava created_at = instante da recusa (ver respond)
            # e pedir de novo na hora era spam infinito p/ a liderança.
            # Data ilegível não bloqueia para sempre; futura conta como
            # recusa recente (fail-closed), como no pedido de amizade.
            existing_request = conn.execute(
                "SELECT status, created_at FROM club_join_requests "
                "WHERE club_id = ? AND CAST(username AS TEXT) = CAST(? AS TEXT)",
                (club_id, username)).fetchone()
            if existing_request and _as_text(existing_request['status']) == 'declined':
                import datetime as _dt_club_join
                declined_at = _club_parse_text(_as_text(existing_request['created_at']))
                if declined_at is not None and \
                        _utcnow_naive() - declined_at < _dt_club_join.timedelta(hours=CLUB_JOIN_DECLINE_COOLDOWN_HOURS):
                    return jsonify({"error": "Este pedido foi recusado recentemente. Aguarde 24 horas para enviar de novo."}), 429
            # Beta 72: pedido recusado/aceito antigo volta a 'pending' —
            # antes o INSERT OR IGNORE mantinha 'declined' para sempre e o
            # jogador nunca conseguia pedir entrada de novo.
            # Beta 121: o WHERE cru não reativava status NULL/BLOB
            # (NULL != 'pending' é NULL) mas a resposta dizia
            # pending_approval — pedido fantasma que a liderança nunca
            # via. COALESCE+CAST reativa qualquer não-pendente.
            conn.execute(
                "INSERT INTO club_join_requests (club_id, username, status) VALUES (?, ?, 'pending') "
                "ON CONFLICT(club_id, username) DO UPDATE SET status = 'pending', "
                "created_at = CURRENT_TIMESTAMP "
                "WHERE COALESCE(CAST(club_join_requests.status AS TEXT), '') != 'pending'",
                (club_id, username)
            )
            return jsonify({"success": True, "pending_approval": True, "message": "Pedido enviado. O líder do clube precisa aprovar sua entrada."})
        conn.execute("INSERT INTO club_members (club_id, username, role) VALUES (?, ?, 'member')", (club_id, username))
        recalc_club_member_count(conn, club_id)  # Beta 137 (300#93)
        _club_join_xp(conn, club_id, username)  # Beta 72: XP de entrada só 1x por usuário/clube
        _club_event(conn, club_id, username, 'join')

    return jsonify({"success": True, "message": f"Você entrou no clube {_as_text(c_row['name'])}!", "welcome_message": _as_text(c_row['welcome_message'])})  # Beta 94: BLOB derrubava o join com 500


# Ciclo 12 (payload): paginas so de membros/mensagens do detalhe
# (?section=members|messages, opt-in aditivo; sem o parametro o
# detalhe e o de sempre). "Mostrar mais" rebaixava o detalhe
# inteiro crescendo o limite (2,57 MB p/ ver 500 membros); a pagina
# devolve so a janela e a tela anexa deduplicando por username/id.
# A ordem dos membros NAO muda (cargo, rating DESC, sem desempate):
# desempate por username e decisao do Gabriel; com rating mudando
# entre cliques pode repetir (dedup na tela) ou pular (reabrir
# mostra), como ja acontecia com members_offset no detalhe cheio.
def _club_members_window(conn, club_id, members_limit,
                         members_offset, known_hashes):
    """Janela de membros do detalhe (mesma consulta/dedup de
    gemea/ordem de sempre) + total + cache de identidades."""
    _avatar_col = ('u.avatar' if known_hashes is None
                   else 'u.avatar_hash AS avatar_hash')
    m_rows = conn.execute(f"""
        SELECT cm.username, cm.role, cm.nickname, cm.title, u.id,
               COALESCE(u.rating, {CLUB_RATING_FALLBACK}) AS rating,
               {_avatar_col}, u.active_frame,
               u.display_name, u.active_banner, u.active_name_effect,
               (SELECT MAX(CAST(su.expires_at AS REAL))
                FROM shop_utilities su
                WHERE CAST(su.username AS TEXT) =
                      CAST(cm.username AS TEXT)
                  AND CAST(su.item_id AS TEXT) =
                      'util_club_highlight_30d')
               AS util_highlight_expires
        FROM club_members cm
        JOIN users u ON CAST(cm.username AS TEXT) = CAST(u.username AS TEXT)
        WHERE cm.club_id = ?
          AND NOT (COALESCE(CAST(u.age_band AS TEXT),'') = 'under_13'
                   OR COALESCE(CAST(u.account_kind AS TEXT),'')
                      = 'child')
        ORDER BY CASE cm.role WHEN 'leader' THEN 0 WHEN 'vice' THEN 1
                 WHEN 'coleader' THEN 2 ELSE 3 END,
                 COALESCE(CAST(u.rating AS INTEGER),
                          {CLUB_RATING_FALLBACK}) DESC
        LIMIT ?  -- Beta 124: gemea TEXT+BLOB deduplicada abaixo
    """, (club_id, (members_offset + members_limit) * 2)).fetchall()
    _seen_members = set()
    m_rows = [r for r in m_rows
              if not (_as_text(r['username']) in _seen_members
                      or _seen_members.add(_as_text(r['username'])))]
    members_total = _safe_int(conn.execute(
        "SELECT COUNT(DISTINCT CAST(username AS TEXT)) AS n "
        "FROM club_members WHERE club_id = ?",
        (club_id,)).fetchone()['n'])
    m_rows = m_rows[members_offset:members_offset + members_limit]
    member_list = []
    _id_cache = {}
    _pending_avatar = []  # Beta 306: fase 2 so dos membros exibidos
    for r in m_rows:
        _uname = _as_text(r['username'])
        if known_hashes is None:
            _fields = _avatar_fields(r['avatar'], None, _uname)
        else:
            _stored = _as_text(r['avatar_hash'])
            _fields, _needs_blob = _stored_avatar_fields(
                _stored, known_hashes, _uname)  # Beta 306
            if _needs_blob:
                _pending_avatar.append(
                    (len(member_list), r['id'], _uname, _stored))
        member_list.append({
            "username": _uname, "role": _as_text(r['role']),
            "rating": _safe_int(r['rating'], CLUB_RATING_FALLBACK),
            "display_name": _as_text(r['display_name']) or _uname,
            "active_banner": _as_text(r['active_banner']),
            "nickname": _as_text(r['nickname']),
            "title": _as_text(r['title']),
            **_fields,
            "active_frame": _as_text(r['active_frame']),
            # Beta 358 (juiz 2): nome colorido na lista de membros
            # (a tela ja aplicava a classe; o payload nao mandava).
            "active_name_effect": _as_text(r['active_name_effect'])
            if _as_text(r['active_name_effect'])
            in NAME_EFFECT_ITEMS else "",
            # Rodada 350: destaque temporario vigente na lista.
            "club_highlight": bool(
                isinstance(r['util_highlight_expires'], (int, float))
                and r['util_highlight_expires'] > time.time())
        })
    _fill_pending_avatars(conn, member_list, _pending_avatar,
                          known_hashes)  # Beta 306
    for _m in member_list:
        _id_cache.setdefault(_m['username'], {
            'display_name': _m['display_name'],
            'active_banner': _m['active_banner'],
            'active_frame': _m['active_frame'],
            'active_name_effect': _m['active_name_effect']})
    return member_list, members_total, _id_cache


def _club_messages_page(conn, club_id, is_member, messages_limit,
                        messages_before_id, id_cache, slim=False,
                        viewer=''):
    """Pagina de mensagens do detalhe (cursor, ordem e teto de
    sempre); nao-membro recebe vazio (Beta 79). slim projeta os
    campos mortos sent_at/sender_banner (Ciclo 12). Ciclo 13:
    mensagem de quem o viewer bloqueou some p/ ele (so esse
    sentido, molde do presente) em detalhe/slim/section; os
    demais membros seguem vendo."""
    if not is_member:
        return [], False
    msg_rows = conn.execute("""
        SELECT m.id, m.sender, m.content, m.sent_at,
               (SELECT COUNT(DISTINCT CAST(r.username AS TEXT))
                FROM club_message_reactions r
                WHERE r.message_id = m.id) AS likes
        FROM club_messages m
        WHERE m.club_id = ?
          AND COALESCE(CAST(m.moderation_state AS TEXT), '') = ''
          AND (CAST(? AS INTEGER) IS NULL OR m.id < ?)
          AND NOT EXISTS (SELECT 1 FROM user_blocks ub
                          WHERE CAST(ub.blocker AS TEXT)
                                = CAST(? AS TEXT)
                            AND CAST(ub.blocked AS TEXT)
                                = CAST(m.sender AS TEXT))
        ORDER BY m.id DESC LIMIT ?
    """, (club_id, messages_before_id, messages_before_id,
          viewer, messages_limit + 1)).fetchall()
    messages_has_more = len(msg_rows) > messages_limit
    msg_rows = msg_rows[:messages_limit]
    _chat_ids = player_identities(
        conn, [r['sender'] for r in msg_rows], cache=id_cache)
    messages = []
    for r in reversed(msg_rows):
        _msg = {"id": r['id'], "sender": _as_text(r['sender']),
                "sender_display_name": display_name_of(
                    _chat_ids, r['sender']),
                # Beta 358 (juiz 2): nome colorido do remetente.
                "sender_name_effect": name_effect_of(
                    _chat_ids, r['sender']),
                "content": _as_text(r['content']),
                "likes": _safe_int(r['likes'])}
        if not slim:
            _msg["sender_banner"] = banner_of(_chat_ids, r['sender'])
            _msg["sent_at"] = _as_text(r['sent_at'])
        messages.append(_msg)
    return messages, messages_has_more


def _club_members_stats_page(conn, club_id, role, member_list):
    """members_stats projetado (slim) so da janela exibida, p/ a
    pagina ?section=members: mesmos valores do detalhe slim sem
    montar o extra inteiro. Visitante recebe [] (como no slim)."""
    if role is None or not member_list:
        return []
    import datetime as _datetime
    names = [m['username'] for m in member_list]
    marks = sql_placeholders(len(names))
    stats = _club_member_stats(conn, names)
    rows = conn.execute(f"""
        SELECT cm.username, cm.role,
               COALESCE(cm.checkins, 0) AS checkins,
               COALESCE(cm.donated, 0) AS donated,
               u.presence_invisible AS presence_invisible,
               (SELECT p.last_seen_at FROM user_presence p
                WHERE CAST(p.username AS TEXT)
                      = CAST(cm.username AS TEXT)
                ORDER BY (CAST(p.last_seen_at AS TEXT) IS NULL) ASC,
                         CAST(p.last_seen_at AS TEXT) DESC
                LIMIT 1) AS last_seen_at
        FROM club_members cm
        JOIN users u ON CAST(u.username AS TEXT)
                        = CAST(cm.username AS TEXT)
        WHERE cm.club_id = ?
          AND CAST(cm.username AS TEXT) IN ({marks})
    """, (club_id, *names)).fetchall()
    # Gemea TEXT+BLOB mescla como no extra (maior cargo, MAX de
    # checkins/donated).
    merged = {}
    for r in rows:
        _name = _as_text(r['username'])
        _row = dict(r)
        if _name not in merged:
            merged[_name] = _row
        else:
            _keep = merged[_name]
            if CLUB_ROLE_RANK.get(_as_text(_row['role']), 0) > \
                    CLUB_ROLE_RANK.get(_as_text(_keep['role']), 0):
                _row['checkins'] = max(_safe_int(_row['checkins']),
                                       _safe_int(_keep['checkins']))
                _row['donated'] = max(_safe_int(_row['donated']),
                                      _safe_int(_keep['donated']))
                merged[_name] = _row
            else:
                _keep['checkins'] = max(_safe_int(_keep['checkins']),
                                        _safe_int(_row['checkins']))
                _keep['donated'] = max(_safe_int(_keep['donated']),
                                       _safe_int(_row['donated']))
    war_points = {}
    for r in conn.execute(f"""
            SELECT username, SUM(points) AS pts FROM (
                SELECT DISTINCT CAST(wg.war_id AS INTEGER) AS wid,
                       CAST(wg.game_id AS TEXT) AS gid,
                       CAST(wg.white_user AS TEXT) AS username,
                       CASE WHEN CAST(wg.winner AS TEXT) = 'draw'
                            THEN {CLUB_WAR_DRAW_POINTS}
                            WHEN CAST(wg.winner AS TEXT) = 'white'
                            THEN {CLUB_WAR_WIN_POINTS}
                            ELSE 0 END AS points
                FROM club_war_games wg
                JOIN club_war_members wm
                  ON CAST(wm.war_id AS INTEGER)
                     = CAST(wg.war_id AS INTEGER)
                 AND CAST(wm.club_id AS INTEGER) = ?
                 AND CAST(wm.username AS TEXT)
                     = CAST(wg.white_user AS TEXT)
                WHERE CAST(wg.white_user AS TEXT) IN ({marks})
                UNION ALL
                SELECT DISTINCT CAST(wg.war_id AS INTEGER) AS wid,
                       CAST(wg.game_id AS TEXT) AS gid,
                       CAST(wg.black_user AS TEXT) AS username,
                       CASE WHEN CAST(wg.winner AS TEXT) = 'draw'
                            THEN {CLUB_WAR_DRAW_POINTS}
                            WHEN CAST(wg.winner AS TEXT) = 'black'
                            THEN {CLUB_WAR_WIN_POINTS}
                            ELSE 0 END AS points
                FROM club_war_games wg
                JOIN club_war_members wm
                  ON CAST(wm.war_id AS INTEGER)
                     = CAST(wg.war_id AS INTEGER)
                 AND CAST(wm.club_id AS INTEGER) = ?
                 AND CAST(wm.username AS TEXT)
                     = CAST(wg.black_user AS TEXT)
                WHERE CAST(wg.black_user AS TEXT) IN ({marks})
            ) AS war_sides GROUP BY username
            """, (club_id, *names, club_id, *names)).fetchall():
        if _as_text(r['username']) in names:
            war_points[_as_text(r['username'])] = _finite_float(
                r['pts'])
    now = _utcnow_naive()
    online_cutoff = (now - _datetime.timedelta(
        seconds=PRESENCE_ONLINE_WINDOW_SECONDS)).strftime(
            '%Y-%m-%d %H:%M:%S')
    online_ceiling = (now + _datetime.timedelta(
        seconds=PRESENCE_FUTURE_TOLERANCE_SECONDS)).strftime(
            '%Y-%m-%d %H:%M:%S')
    page = []
    for name in names:
        row = merged.get(name, {})
        st = stats[name]
        checkins = _safe_int(row.get('checkins'))
        donated = _safe_int(row.get('donated'))
        page.append({
            'username': name,
            'online': bool(
                isinstance(row.get('last_seen_at'), str)
                and online_cutoff <= row['last_seen_at']
                <= online_ceiling
                and not presence_invisible_value(
                    row.get('presence_invisible'))),
            'wins': st['wins'], 'draws': st['draws'],
            'losses': st['losses'], 'week_games': st['week_games'],
            'contribution': round(
                war_points.get(name, 0) + checkins
                + donated / CLUB_CONTRIBUTION_DONATED_COINS_PER_POINT,
                1),
            'checkins': checkins, 'donated': donated,
        })
    return page

@social_bp.route('/clubs/<int:club_id>', methods=['GET'])
@rate_limit(max_requests=CLUB_READ_RATE_LIMIT, window_seconds=SOCIAL_RATE_WINDOW_SECONDS)
def clubs_detail(club_id):
    """Detalhe do clube: membros, mensagens, desafios, enquetes e guerras. Acesso: logado;
    clube publico aberto a logado, clube privado so para membro.
    """
    username = session.get('username') or ''
    if not _id_in_range(club_id):  # Beta 72: id gigante não quebra o bind
        return jsonify({"error": "Clube não encontrado."}), 404
    with get_db() as conn:
        c_row = conn.execute(f"SELECT {_CLUB_ROW_COLUMNS} FROM clubs WHERE id = ?", (club_id,)).fetchone()
        if not c_row:
            return jsonify({"error": "Clube não encontrado."}), 404

        badge_id = c_row['badge_id']
        # Beta 106 (300#76): idem à lista — BLOB decodificado antes da busca.
        badge_info = CLAN_BADGES.get(_safe_int(badge_id, CLUB_BADGE_ID_DEFAULT), CLAN_BADGES[CLUB_BADGE_ID_DEFAULT])
        member_row = conn.execute(
            "SELECT role FROM club_members WHERE club_id = ? AND CAST(username AS TEXT) = CAST(? AS TEXT)", (club_id, username)
        ).fetchone()
        if _as_text(c_row['privacy']) != 'public' and not member_row:  # Beta 94: BLOB 'public' virava privado
            return jsonify({"error": "Este clube é privado. Entre nele para ver membros, mensagens e desafios."}), 403

        # Beta 142 (500#270/#469, parcial backend): paginacao opcional
        # de membros/chat. Sem parametros, o payload e o de sempre
        # (500 membros/40 mensagens) p/ a tela atual; com
        # members_limit/members_offset e messages_limit/
        # messages_before_id, a tela pode pedir paginas menores e
        # navegar o historico do chat sem redesenhar tudo. Valores
        # fora da faixa caem no padrao (nunca 500 nem pagina gigante).
        members_limit = parse_bounded_integer(
            request.args.get('members_limit'), 1, CLUB_DETAIL_MEMBERS_LIMIT) or CLUB_DETAIL_MEMBERS_LIMIT
        # Ciclo 13 (adversarial P3): offset alem do teto clamp no
        # teto (pagina vazia), nao volta a pagina 0 duplicando.
        # Ciclo 14: helper unico sem 500 em digito Unicode/gigante.
        members_offset = _offset_clamped(
            request.args.get('members_offset'),
            CLUB_DETAIL_MEMBERS_OFFSET_MAX)
        messages_limit = parse_bounded_integer(
            request.args.get('messages_limit'), 1, CLUB_DETAIL_MESSAGES_MAX_LIMIT) or CLUB_DETAIL_MESSAGES_DEFAULT_LIMIT
        messages_before_id = parse_bounded_integer(
            request.args.get('messages_before_id'), 1, 2_147_483_647)
        # Beta 306: com opt-in, le so o hash gravado (padrao Beta 305).
        known_hashes = _known_avatar_hashes()  # Beta 157 (300#149)
        # Ciclo 3: slim = tela pediu members_limit. Ciclo 12:
        # section=members|messages devolve so a pagina (opt-in;
        # valor desconhecido cai no detalhe de sempre). A guarda
        # de privacidade acima roda antes, igual p/ a secao.
        _slim = 'members_limit' in request.args
        _section = request.args.get('section')
        # Ciclo 13 (payload): defer=utilities,management (opt-in,
        # so com slim; sem slim/valor invalido = detalhe de
        # sempre) adia os paineis recolhidos; section=utilities|
        # management devolve so aquela parte do extra slim.
        _deferred = []
        if _slim and request.args.get('defer'):
            for _part in request.args['defer'].split(','):
                if _part in ('utilities', 'management') \
                        and _part not in _deferred:
                    _deferred.append(_part)
        _my_role = (_club_role_value(member_row['role'])
                    if member_row else None)
        if _section == 'members':
            member_list, members_total, _id_cache = \
                _club_members_window(
                    conn, club_id, members_limit, members_offset,
                    known_hashes)
            return jsonify({
                "success": True,
                "members": member_list,
                "members_stats": _club_members_stats_page(
                    conn, club_id, _my_role, member_list),
                "members_total": members_total,
                "members_offset": members_offset,
                "members_limit": members_limit,
            })
        if _section in ('utilities', 'management'):
            return jsonify({
                "success": True,
                "extra": _club_extra_payload(
                    conn, c_row, username, _my_role,
                    members_window=None, slim=True,
                    id_cache={}, parts={_section}),
            })
        if _section == 'messages':
            messages, messages_has_more = _club_messages_page(
                conn, club_id, member_row is not None,
                messages_limit, messages_before_id, {}, slim=True,
                viewer=username)
            return jsonify({
                "success": True,
                "messages": messages,
                "messages_has_more": messages_has_more,
                "messages_next_before_id": (
                    messages[0]["id"]
                    if messages and messages_has_more else None),
            })
        member_list, members_total, _id_cache = \
            _club_members_window(
                conn, club_id, members_limit, members_offset,
                known_hashes)

        # Beta 79: o histórico do chat é conversa interna — clube
        # público mostra preview, mas as mensagens só para membro.
        messages, messages_has_more = _club_messages_page(
            conn, club_id, member_row is not None, messages_limit,
            messages_before_id, _id_cache, slim=_slim,
            viewer=username)

        # Beta 70: só desafios dentro da janela de 1 dia que o aceite usa —
        # antes, um desafio vencido continuava aparecendo como aberto na
        # lista (e o aceite respondia "já aceito ou cancelado").
        # Beta 129 (500#271): desafios sao internos (nao-membro nao le).
        ch_rows = conn.execute(f"""
            SELECT id, creator, time_control, mode, status, game_id, created_at
            FROM club_challenges
            WHERE club_id = ? AND CAST(status AS TEXT) = 'open'
              AND CAST(created_at AS TEXT) BETWEEN datetime('now', '-1 day') AND datetime('now', '+1 day')  -- Beta 124: mesma janela do aceite
              -- Ciclo 12 (adversarial P2): desafio de par bloqueado
              -- (qualquer sentido) some do detalhe, como das
              -- notificacoes; o aceite recusa com erro generico.
              AND NOT EXISTS (SELECT 1 FROM user_blocks ub
                              WHERE (CAST(ub.blocker AS TEXT) = CAST(? AS TEXT)
                                     AND CAST(ub.blocked AS TEXT) = CAST(club_challenges.creator AS TEXT))
                                 OR (CAST(ub.blocked AS TEXT) = CAST(? AS TEXT)
                                     AND CAST(ub.blocker AS TEXT) = CAST(club_challenges.creator AS TEXT)))
            ORDER BY id DESC LIMIT {CLUB_DETAIL_CHALLENGES_LIMIT}
        """, (club_id, username, username)).fetchall()
        # Ciclo 4: nao-membro nao resolve identidades que seriam
        # descartadas logo abaixo (challenges sai [] p/ ele).
        _ch_ids = (player_identities(
            conn, [r['creator'] for r in ch_rows], cache=_id_cache)
            if member_row else {})
        challenges = [{
            "id": r['id'], "creator": _as_text(r['creator']),
            "creator_display_name": display_name_of(_ch_ids, r['creator']),  # Beta 294
            "creator_banner": banner_of(_ch_ids, r['creator']),  # Beta 294
            "time_control": _as_text(r['time_control']),  # Beta 94
            "mode": _as_text(r['mode']), "status": _as_text(r['status']),  # Beta 94
            # Beta 72: game_id do desafio só para quem criou (jogador dele).
            "game_id": _as_text(r['game_id']) if _as_text(r['creator']) == username else None,  # Beta 94
            "created_at": _as_text(r['created_at'])  # Beta 94
        } for r in ch_rows]
        if not member_row:
            challenges = []  # Beta 129 (500#271)
        if _slim:
            # Ciclo 12: campos mortos do desafio no slim.
            challenges = [
                {key: ch[key] for key in (
                    'id', 'creator', 'creator_display_name',
                    'creator_banner', 'time_control', 'mode')}
                for ch in challenges]
        join_requests = []
        # Beta 71: toda a liderança (líder/vice/colíder) vê e responde pedidos.
        if member_row and _club_is_officer(_my_role):  # Beta 100/Ciclo 4: cargo ja lido e saneado
            _jr_rows = conn.execute(
                    # Beta 131 (500#269): mesma janela de 30 dias do
                    # responder — pedido velho nao esconde o novo
                    # atras do LIMIT 100 (fail-closed p/ futuro/lixo).
                    # Ciclo 14 (adversarial P3): pedido de quem ESTE
                    # oficial bloqueou some da lista dele (molde do
                    # presente: so quem-ve x candidato); terceiro
                    # oficial sem bloqueio segue vendo, aprovar
                    # segue barrado pelo lider que bloqueou e
                    # recusar segue livre.
                    "SELECT username, created_at FROM club_join_requests WHERE club_id = ? AND CAST(status AS TEXT) = 'pending' "
                    f"AND CAST(created_at AS TEXT) BETWEEN datetime('now', '-{CLUB_JOIN_REQUEST_TTL_DAYS} days') AND datetime('now', '+{CLUB_JOIN_REQUEST_FUTURE_TOLERANCE_DAYS} day') "
                    "AND NOT EXISTS (SELECT 1 FROM user_blocks ub "
                    "WHERE CAST(ub.blocker AS TEXT) = CAST(? AS TEXT) "
                    "AND CAST(ub.blocked AS TEXT) = "
                    "CAST(club_join_requests.username AS TEXT)) "
                    f"ORDER BY CAST(created_at AS TEXT) ASC LIMIT {CLUB_JOIN_REQUESTS_PAYLOAD_LIMIT}",
                    (club_id, username)
                ).fetchall()
            _jr_ids = player_identities(conn, [r['username'] for r in _jr_rows], cache=_id_cache)  # Beta 294
            join_requests = [{
                "username": _as_text(r['username']),
                "display_name": display_name_of(_jr_ids, r['username']),  # Beta 294
                "active_banner": banner_of(_jr_ids, r['username']),  # Beta 294
                # Ciclo 12: created_at morto no slim.
                **({} if _slim else
                   {"created_at": _as_text(r['created_at'])})}
                for r in _jr_rows]

        # Ciclo 3 (clubes Fase A/B): quem pede members_limit (tela
        # atual, 50) recebe o detalhe enxuto — members_stats so da
        # janela exibida, nao-membro sem stats, duplicacoes fora e
        # historico de guerra leve. Sem o parametro (aba antiga) o
        # payload e identico ao de antes, campo a campo.
        _parts = None
        if _deferred:
            _parts = {'core', 'utilities', 'management'} \
                - set(_deferred)
        extra = _club_extra_payload(
            conn, c_row, username, _my_role,
            members_window=[m['username'] for m in member_list]
            if _slim else None,
            slim=_slim, id_cache=_id_cache, parts=_parts)
        if _deferred:
            extra['deferred'] = _deferred
        _leader_id = player_identities(conn, [c_row['leader']], cache=_id_cache)  # Beta 294
    # Beta 87 (B3): is_member pela linha do membro, não pela lista
    # truncada em LIMIT 500 (membro além dos 500 aparecia como visitante).
    is_member = member_row is not None
    _payload = {
        "success": True,
        "club": {
            "id": c_row['id'], "name": _as_text(c_row['name']), "description": _as_text(c_row['description']), "leader": _as_text(c_row['leader']),  # Beta 94
            # Beta 294: lider com nome/capa atuais no cabecalho.
            "leader_display_name": display_name_of(_leader_id, c_row['leader']),
            "leader_banner": banner_of(_leader_id, c_row['leader']),
            "badge_id": _safe_int(badge_id, CLUB_BADGE_ID_DEFAULT), "badge_name": badge_info["name"],  # Beta 111 (#178): badge_icon era sempre '' (campo morto)
            "privacy": _as_text(c_row['privacy']), "min_rating": _safe_int(c_row['min_rating'], 0),  # Beta 88/94
            "member_count": _safe_int(c_row['member_count'], 0),  # Beta 88: 'abc' virava string no payload
            "is_member": is_member, "is_leader": _as_text(c_row['leader']) == username  # Beta 106 (300#87/#105): líder BLOB não se via líder
        },
        "members": member_list,
        # Beta 142 (500#270/#469): metadados de paginacao p/ a tela.
        "members_total": members_total,
        "members_offset": members_offset,
        "members_limit": members_limit,
        "messages": messages,
        "messages_has_more": messages_has_more,
        "messages_next_before_id": messages[0]["id"] if messages and messages_has_more else None,
        "challenges": challenges,
        "join_requests": join_requests,
        "extra": extra
    }
    if _slim:
        # Ciclo 12: escalares mortos do clube no slim.
        for _dead in ('badge_name', 'is_leader', 'leader_banner'):
            _payload['club'].pop(_dead, None)
        # Ciclo 13 (carona): eco members_limit/offset fora do
        # detalhe slim (front usa members_total; section=members
        # segue com os dois) e avatar '' com hash presente fora
        # (hash/unchanged ficam: foto removida nao ressuscita).
        _payload.pop('members_limit', None)
        _payload.pop('members_offset', None)
        for _m in _payload['members']:
            if _m.get('avatar') == '' and 'avatar_hash' in _m:
                _m.pop('avatar', None)
    return jsonify(_payload)

@social_bp.route('/clubs/<int:club_id>/join_requests/respond', methods=['POST'])
@rate_limit(max_requests=CLUB_MANAGE_RATE_LIMIT, window_seconds=SOCIAL_RATE_WINDOW_SECONDS)
def clubs_respond_join_request(club_id):
    """Aprova ou recusa pedido de entrada no clube. Acesso: lideranca do clube (lider, vice ou
    colider).
    """
    if not _id_in_range(club_id):
        return jsonify({"error": "Clube não encontrado."}), 404
    data = _json_dict(request.get_json(silent=True))  # Beta 96: corpo nao-objeto nao e 500
    username = session.get('username') or ''
    candidate = _text_field(data.get('username', '')).strip()
    accept = data.get('accept')
    if not isinstance(accept, bool):  # Beta 95: 'true'/1/ausente não vira recusa destrutiva
        return jsonify({"error": "Resposta inválida."}), 400
    if not username or not candidate:
        return jsonify({"error": "Dados inválidos."}), 400
    with get_db() as conn:
        conn.execute("BEGIN IMMEDIATE")
        club = conn.execute(f"SELECT {_CLUB_ROW_COLUMNS} FROM clubs WHERE id = ?", (club_id,)).fetchone()
        if not club:
            return jsonify({"error": "Clube não encontrado."}), 404
        # Beta 71: vice-líder e colíder também aprovam pedidos de entrada.
        if not _club_is_officer(_club_role(conn, club_id, username)):
            return jsonify({"error": "Somente a liderança pode aprovar pedidos de entrada."}), 403
        # Beta 131: candidato com caixa/acento diferente resolve p/ a
        # conta real; aprovar o proprio pedido segue recusado.
        candidate = _canonical_username(conn, candidate)
        if candidate == username:
            return jsonify({"error": "Dados inválidos."}), 400
        pending = conn.execute(
            "SELECT created_at FROM club_join_requests WHERE club_id = ? AND CAST(username AS TEXT) = CAST(? AS TEXT) AND CAST(status AS TEXT) = 'pending'",
            (club_id, candidate)
        ).fetchone()
        if not pending:
            return jsonify({"error": "Pedido não encontrado."}), 404
        # Beta 131 (500#269): pedido com mais de 30 dias (ou data
        # ilegivel/futura distante) expira fail-closed, como o
        # convite — aceitar pedido esquecido nao e consentimento
        # atual. Vira 'expired' (sem cooldown: pode pedir de novo).
        if _timestamp_expired(pending['created_at'], days=CLUB_JOIN_REQUEST_TTL_DAYS):
            conn.execute(
                "UPDATE club_join_requests SET status = 'expired' "
                "WHERE club_id = ? AND CAST(username AS TEXT) = CAST(? AS TEXT) "
                "AND CAST(status AS TEXT) = 'pending'",
                (club_id, candidate))
            return jsonify({"error": "Este pedido de entrada expirou."}), 410
        if accept:
            user = conn.execute(f"SELECT COALESCE(rating, {CLUB_RATING_FALLBACK}) AS rating FROM users WHERE CAST(username AS TEXT) = CAST(? AS TEXT)", (candidate,)).fetchone()
            if not user:
                return jsonify({"error": "Usuário não encontrado."}), 404
            if _safe_int(user['rating'], CLUB_RATING_FALLBACK) < _safe_int(club['min_rating'], 0):  # Beta 80
                return jsonify({"error": "O jogador não atinge o rating mínimo do clube."}), 403
            # Beta 133 (500#248): candidato ja membro consome o pedido
            # como aceito (antes ficava pendente ate expirar, acionavel
            # na caixa); outros erros seguem sem consumir.
            if _club_role(conn, club_id, candidate) or conn.execute(
                    "SELECT 1 FROM club_members WHERE club_id = ? AND CAST(username AS TEXT) = CAST(? AS TEXT)",
                    (club_id, candidate)).fetchone():
                conn.execute(
                    "UPDATE club_join_requests SET status = 'accepted' "
                    "WHERE club_id = ? AND CAST(username AS TEXT) = CAST(? AS TEXT) "
                    "AND CAST(status AS TEXT) = 'pending'", (club_id, candidate))
                return jsonify({"success": True, "accepted": True, "already_member": True,
                                # Ciclo 3 (Fase C): patch local.
                                "username": candidate,
                                "member_count": _safe_int(club['member_count'], 0)})
            join_error = _club_can_join(conn, club, candidate)
            if join_error:
                return join_error
            conn.execute("INSERT OR IGNORE INTO club_members (club_id, username, role) VALUES (?, ?, 'member')", (club_id, candidate))
            recalc_club_member_count(conn, club_id)  # Beta 137 (300#93)
            _club_join_xp(conn, club_id, candidate)  # Beta 72: XP de entrada só 1x
            _club_event(conn, club_id, candidate, 'join')
        # Beta 121: recusa grava created_at = instante da recusa, que
        # alimenta o cooldown de 24 h do novo pedido (a tabela não tem
        # responded_at; mesmo truque do pedido de amizade). A guarda
        # 'pending' + rowcount fecha a dupla resposta concorrente.
        if accept:
            claimed_request = conn.execute(
                "UPDATE club_join_requests SET status = 'accepted' "
                "WHERE club_id = ? AND CAST(username AS TEXT) = CAST(? AS TEXT) "
                "AND CAST(status AS TEXT) = 'pending'",
                (club_id, candidate))
        else:
            claimed_request = conn.execute(
                "UPDATE club_join_requests SET status = 'declined', "
                "created_at = CURRENT_TIMESTAMP "
                "WHERE club_id = ? AND CAST(username AS TEXT) = CAST(? AS TEXT) "
                "AND CAST(status AS TEXT) = 'pending'",
                (club_id, candidate))
        if claimed_request.rowcount != 1:
            conn.rollback()
            return jsonify({"error": "Pedido não encontrado."}), 404
        # Ciclo 3 (Fase C): patch local (sem recarregar o detalhe).
        _patch = {"username": candidate,
                  "member_count": _safe_int(conn.execute(
                      "SELECT member_count FROM clubs WHERE id = ?",
                      (club_id,)).fetchone()['member_count'], 0)}
        if accept:
            _patch.update(_club_member_patch(conn, club_id, candidate))
            # Ciclo 5: records completo so quando entrou membro novo
            # (media/best acompanham; recusa/already_member sem campo).
            _patch["records"] = _club_records(conn, club_id)
    return jsonify({"success": True, "accepted": accept, **_patch})


@social_bp.route('/clubs/<int:club_id>/message', methods=['POST'])
@rate_limit(max_requests=CLUB_CHAT_MESSAGE_RATE_LIMIT, window_seconds=SOCIAL_RATE_WINDOW_SECONDS)
def clubs_message(club_id):
    """Envia mensagem ao chat do clube. Acesso: membro do clube nao silenciado."""
    if not _id_in_range(club_id):
        return jsonify({"error": "Clube não encontrado."}), 404
    data = _json_dict(request.get_json(silent=True))  # Beta 96: corpo nao-objeto nao e 500
    username = session.get('username') or ''
    # Beta 98: conteúdo não-texto é recusado (antes gravava "['x']" no chat).
    if 'content' in data and not isinstance(data.get('content'), str):
        return jsonify({"error": "Mensagem inválida."}), 400
    content = _text_field(data.get('content', '')).strip()
    _sticker_req = 'sticker' in data
    if _sticker_req and content:
        return jsonify({"error": "Adesivo inválido."}), 400
    if is_reserved_sticker_text(content):
        return jsonify({"error": "Mensagem inválida."}), 400
    if len(content) > CLUB_MESSAGE_MAX_CHARS:  # Beta 129 (500#273)
        return jsonify({"error": "Mensagem inválida."}), 400
    if _message_has_unsafe_chars(content):  # Beta 131 (500#234)
        return jsonify({"error": "Mensagem inválida."}), 400
    if not username or (not content and not _sticker_req):
        return jsonify({"error": "Mensagem inválida."}), 400

    with get_db() as conn:
        conn.execute("BEGIN IMMEDIATE")  # Beta 72: trava como os demais POSTs
        member = conn.execute("SELECT muted_until FROM club_members WHERE club_id = ? AND CAST(username AS TEXT) = CAST(? AS TEXT)", (club_id, username)).fetchone()
        if not member:
            return jsonify({"error": "Você precisa ser membro do clube para enviar mensagens."}), 403
        if _mod_restriction(conn, username, ('chat',)):
            return jsonify({"error": _mod_restriction_error(None),
                            "error_code": "moderation_restricted"}), 403
        # Beta 71: membro silenciado pela liderança não posta até vencer o prazo.
        if _club_is_muted(member):  # Beta 92
            return jsonify({"error": "Você está silenciado neste clube por enquanto."}), 403
        if _sticker_req:
            content, _sticker_err = resolve_sticker(conn, username, data)
            if _sticker_err:
                return jsonify({"error": _sticker_err[0]}), _sticker_err[1]
        cursor = conn.cursor()
        cursor.execute("INSERT INTO club_messages (club_id, sender, content) VALUES (?, ?, ?)", (club_id, username, content))
        message_id = cursor.lastrowid
        # Ciclo 3 (Fase C): mensagem completa p/ append local.
        _message = _club_message_dict(conn, message_id)

    return jsonify({"success": True, "message_id": message_id,
                    "message": _message})

def _club_challenge_mode_ok(time_control, mode):
    """Beta 106 (300#85): o modo do desafio precisa casar com o ritmo —
    bullet < 3 min, blitz < 10 min, rapid <= 30 min (a mesma conta do
    categorize_time_control, com o acréscimo); 'classic' segue a regra
    Bermuda (o aceite já recusava ritmo fora dos CLASSIC_MODES)."""
    tc = parse_time_control(time_control)
    if tc is None:
        return False
    category = categorize_time_control(tc[0], tc[1])
    if mode == 'classic':
        return category in CLASSIC_MODES
    return category == mode


@social_bp.route('/clubs/<int:club_id>/challenge', methods=['POST'])
@rate_limit(max_requests=CLUB_CHALLENGE_RATE_LIMIT, window_seconds=SOCIAL_RATE_WINDOW_SECONDS)
def clubs_challenge(club_id):
    """Cria desafio interno do clube aguardando oponente. Acesso: membro nao silenciado com Google
    vinculado.
    """
    if not _id_in_range(club_id):
        return jsonify({"error": "Clube não encontrado."}), 404
    data = _json_dict(request.get_json(silent=True))  # Beta 96: corpo nao-objeto nao e 500
    username = session.get('username') or ''
    time_control = _text_field(data.get('time_control', DEFAULT_TIME_CONTROL))
    mode = _text_field(data.get('mode', 'blitz'))

    if not username:
        return jsonify({"error": "Não autenticado."}), 401
    # Beta 292 (regra do Gabriel): desafio de clube nao e convite
    # direto nem link -- so ritmo pronto, sem personalizado.
    if not is_preset_time_control(time_control):
        return jsonify({"error": "Controle de tempo inválido."}), 400
    if mode not in {'bullet', 'blitz', 'rapid', 'classic'}:
        return jsonify({"error": "Modo de desafio inválido."}), 400
    if not _club_challenge_mode_ok(time_control, mode):
        # Beta 106 (300#85): 'bullet 1800,0' ou 'rapid 60,0' criavam partida
        # ranqueada com o ritmo de um modo e o rótulo de outro.
        return jsonify({"error": "Modo incompatível com o ritmo do desafio."}), 400

    with get_db() as conn:
        # Beta 70 (bug reproduzido): criar desafio de clube não tinha trava,
        # dedup nem expiração — o mesmo membro criava quantos desafios
        # abertos quisesse (dois POSTs = duas linhas 'open'), enchendo a
        # lista do clube (LIMIT 10) e escondendo os desafios dos outros.
        # Agora roda serializado: expira os velhos do clube (mesma regra de
        # 1 dia do aceite) e recusa um segundo desafio aberto do mesmo
        # criador, como o desafio direto já fazia com 409.
        conn.execute("BEGIN IMMEDIATE")
        if not google_account_is_linked(conn, username):
            return jsonify({"error": "Para jogar online, conecte uma conta Google ao seu perfil."}), 403
        member = conn.execute("SELECT muted_until FROM club_members WHERE club_id = ? AND CAST(username AS TEXT) = CAST(? AS TEXT)", (club_id, username)).fetchone()
        if not member:
            return jsonify({"error": "Você precisa ser membro do clube para criar desafios."}), 403
        if _club_is_muted(member):  # Beta 129 (500#274)
            return jsonify({"error": "Você está silenciado neste clube."}), 403

        conn.execute(f"UPDATE club_challenges SET status = 'expired' WHERE club_id = ? AND CAST(status AS TEXT) = 'open' AND (created_at IS NULL OR CAST(created_at AS TEXT) NOT BETWEEN datetime('now', '-{CLUB_CHALLENGE_TTL_DAYS} day') AND datetime('now', '+{CLUB_CHALLENGE_FUTURE_TOLERANCE_DAYS} day'))", (club_id,))  # Beta 123: futuro/BLOB nao e desafio eterno
        existing_open = conn.execute(
            "SELECT id FROM club_challenges WHERE club_id = ? AND CAST(creator AS TEXT) = CAST(? AS TEXT) AND CAST(status AS TEXT) = 'open' ORDER BY id ASC LIMIT 1",
            (club_id, username)).fetchone()
        if existing_open:
            return jsonify({"error": "Você já tem um desafio aberto neste clube. Aguarde alguém aceitar ou cancele o anterior.",
                            "challenge_id": existing_open['id']}), 409

        cursor = conn.cursor()
        cursor.execute("""
            INSERT INTO club_challenges (club_id, creator, time_control, mode, status)
            VALUES (?, ?, ?, ?, 'open')
        """, (club_id, username, time_control, mode))
        cid = cursor.lastrowid
        # Ciclo 3 (Fase C): desafio criado p/ prepend local.
        _challenge = _club_challenge_dict(conn, cid, username)

    return jsonify({"success": True, "challenge_id": cid,
                    "challenge": _challenge})

@social_bp.route('/clubs/<int:club_id>/accept_challenge', methods=['POST'])
@rate_limit(max_requests=CLUB_CHALLENGE_RATE_LIMIT, window_seconds=SOCIAL_RATE_WINDOW_SECONDS)
def clubs_accept_challenge(club_id):
    """Aceita desafio interno e cria a partida. Acesso: membro nao silenciado com Google vinculado,
    diferente do criador.
    """
    if not _id_in_range(club_id):
        return jsonify({"error": "Clube não encontrado."}), 404
    data = _json_dict(request.get_json(silent=True))  # Beta 96: corpo nao-objeto nao e 500
    username = session.get('username') or ''
    challenge_id = parse_bounded_integer(data.get('challenge_id'), 1, 2_147_483_647)

    if not username or challenge_id is None:
        return jsonify({"error": "Dados inválidos."}), 400

    with get_db() as conn:
        conn.execute("BEGIN IMMEDIATE")
        if not google_account_is_linked(conn, username):
            return jsonify({"error": "Para jogar online, conecte uma conta Google ao seu perfil."}), 403
        member = conn.execute("SELECT muted_until FROM club_members WHERE club_id = ? AND CAST(username AS TEXT) = CAST(? AS TEXT)", (club_id, username)).fetchone()
        if not member:
            return jsonify({"error": "Você precisa ser membro do clube para aceitar desafios."}), 403
        if _club_is_muted(member):  # Beta 129 (500#274)
            return jsonify({"error": "Você está silenciado neste clube."}), 403

        conn.execute(f"UPDATE club_challenges SET status = 'expired' WHERE club_id = ? AND CAST(status AS TEXT) = 'open' AND (created_at IS NULL OR CAST(created_at AS TEXT) NOT BETWEEN datetime('now', '-{CLUB_CHALLENGE_TTL_DAYS} day') AND datetime('now', '+{CLUB_CHALLENGE_FUTURE_TOLERANCE_DAYS} day'))", (club_id,))  # Beta 123: futuro/BLOB nao e desafio eterno
        ch = conn.execute(
            "SELECT creator, time_control, mode, status, game_id FROM club_challenges WHERE id = ? AND club_id = ?",
            (challenge_id, club_id)
        ).fetchone()
        if not ch:
            return jsonify({"error": "Desafio não encontrado."}), 404
        if not google_account_is_linked(conn, _as_text(ch['creator'])):  # Beta 129 (500#274) BLOB
            return jsonify({"error": "Para jogar online, os dois jogadores precisam vincular uma conta Google."}), 403

        creator = _as_text(ch['creator'])  # Beta 129 (500#274)
        time_control = _as_text(ch['time_control'])
        challenge_mode = _as_text(ch['mode']) or 'blitz'  # Beta 106 (300#85): modo BLOB não casava 'classic' no ramo Bermuda
        status = _as_text(ch['status'])  # Beta 129 (500#274)
        existing_gid = _as_text(ch['game_id']) or None

        if status == 'accepted' and existing_gid:
            # Beta 72: game_id só para os jogadores da partida do desafio.
            game = conn.execute(
                "SELECT white_user, black_user FROM games WHERE id = ?", (existing_gid,)).fetchone()
            if not game or username not in (game['white_user'], game['black_user']):
                return jsonify({"error": "Desafio já aceito ou cancelado."}), 403
            return jsonify({"success": True, "game_id": existing_gid})
        if status != 'open':
            return jsonify({"error": "Desafio já aceito ou cancelado."}), 400
        if creator == username:
            return jsonify({"error": "Você não pode aceitar seu próprio desafio."}), 400
        # Ciclo 12 (adversarial P2): desafio interno era o caminho de
        # partida PvP que restou sem guarda de bloqueio (fila/revanche
        # fecharam no ciclo 11). Bloqueio em qualquer sentido recusa
        # com o erro generico de desafio indisponivel, sem revelar o
        # bloqueio e sem criar partida; terceiro membro aceita normal.
        if block_between(conn, creator, username):
            return jsonify({"error": "Desafio já aceito ou cancelado."}), 400
        # Beta 72: criador que saiu do clube não tem desafio aceitável.
        if not conn.execute(
                "SELECT 1 FROM club_members WHERE club_id = ? AND CAST(username AS TEXT) = CAST(? AS TEXT)",
                (club_id, creator)).fetchone():
            conn.execute(
                "UPDATE club_challenges SET status = 'cancelled' WHERE id = ? AND CAST(status AS TEXT) = 'open'",
                (challenge_id,))
            return jsonify({"error": "O criador do desafio saiu do clube."}), 409
        # Beta 116 (#86/S13): a consulta 'calibrated' duplicava, mais
        # fraca (google_sub vazio passava), as duas checagens de
        # google_account_is_linked acima — removida. Desafio próprio
        # agora cai no 400 logo abaixo, não num 403 de Google.
        # Beta 68: trava comum do par antes da conferência de partida
        # ativa — a mesma que fila/join/direto/revanche tomam.
        lock_user_games_pair(conn, creator, username)
        active = conn.execute(
            "SELECT 1 FROM games WHERE CAST(status AS TEXT) = 'active' AND (CAST(white_user AS TEXT) IN (?, ?) OR CAST(black_user AS TEXT) IN (?, ?)) LIMIT 1",
            (creator, username, creator, username)
        ).fetchone()
        if active:
            return jsonify({"error": "Um dos jogadores já está em uma partida ativa."}), 409
        if not is_preset_time_control(time_control):  # Beta 292: clube so ritmo pronto
            return jsonify({"error": "Controle de tempo do desafio é inválido."}), 400
        if not _club_challenge_mode_ok(time_control, challenge_mode):
            # Beta 106 (300#85): defesa para desafio legado com modo e
            # ritmo divergentes (a criação já recusa desde esta beta).
            return jsonify({"error": "Modo do desafio incompatível com o ritmo."}), 400

        t_parts = time_control.split(',')
        time_initial = int(t_parts[0])
        time_increment = int(t_parts[1]) if len(t_parts) > 1 else 0
        game_id = secrets.token_urlsafe(CLUB_CHALLENGE_GAME_ID_BYTES)

        white_user = creator if random.random() < CLUB_CHALLENGE_WHITE_DRAW_THRESHOLD else username
        black_user = username if white_user == creator else creator

        is_bermuda = challenge_mode == 'classic'
        bermuda_mode = categorize_time_control(time_initial, time_increment) if is_bermuda else ''
        if is_bermuda and bermuda_mode not in CLASSIC_MODES:
            return jsonify({"error": "Este ritmo não vale para o rating Bermuda."}), 400
        # Beta 289 (500#275): ranqueado so em ritmo pronto e ate o teto
        # diario do par (conta as partidas ranqueadas de desafio de
        # clube criadas hoje entre os dois, qualquer cor/clube); acima
        # disso a partida nasce amistosa, sem recusar o jogo.
        _rated = 0
        if not is_bermuda and canonical_time_control(time_control) in TIME_CONTROLS:
            _pair_rated_today = _safe_int(conn.execute(
                "SELECT COUNT(*) AS n FROM club_challenges cc "
                "JOIN games g ON CAST(g.id AS TEXT) = CAST(cc.game_id AS TEXT) "
                "WHERE COALESCE(CAST(g.rated AS INTEGER), 0) = 1 "
                # Ciclo 9 P0: a funcao date do SQLite nao tem regra no tradutor
                # e no PG virava text >= date (500 em todo aceite de
                # desafio de clube ranqueado). substr(datetime('now'),
                # 1, 10) e o mesmo dia UTC em texto nos dois bancos.
                "AND CAST(g.created_at AS TEXT) >= substr(datetime('now'), 1, 10) "
                "AND ((CAST(g.white_user AS TEXT) = ? AND CAST(g.black_user AS TEXT) = ?) "
                "OR (CAST(g.white_user AS TEXT) = ? AND CAST(g.black_user AS TEXT) = ?))",
                (creator, username, username, creator)).fetchone()['n'])
            _rated = 1 if _pair_rated_today < CLUB_CHALLENGE_RATED_PAIR_DAILY_MAX else 0
        # Beta 166 (300#41/#95): INSERT unico (core/db.insert_game).
        insert_game(conn, game_id=game_id, white_user=white_user,
                    black_user=black_user, creator_user=creator,
                    creator_color='random', game_type='pvp',
                    time_initial=time_initial, time_increment=time_increment,
                    white_time=float(time_initial),
                    black_time=float(time_initial),
                    last_move_time=time.time(), status='active',
                    rated=_rated, classic_mode=bermuda_mode)

        claimed = conn.execute(
            "UPDATE club_challenges SET status = 'accepted', game_id = ? WHERE id = ? AND club_id = ? AND CAST(status AS TEXT) = 'open'",
            (game_id, challenge_id, club_id)
        )
        if claimed.rowcount != 1:
            conn.rollback()
            return jsonify({"error": "Desafio já aceito ou cancelado."}), 409

    return jsonify({"success": True, "game_id": game_id, "white_user": white_user, "black_user": black_user})

def _club_cancel_member_open_items(conn, club_id, username):
    """Beta 106 (300#84): sair/expulso cancela os itens abertos do membro —
    desafios abertos, convites (enviados e recebidos) e pedidos de entrada
    pendentes. Sem isso, o desafio do ex-membro seguia aceitável (só era
    cancelado preguiçosamente no aceite, com 409) e o convite dele seguia
    válido. Roda dentro da transação de leave/kick; os UPDATEs só tocam o
    estado aberto/pendente (nada já respondido muda)."""
    conn.execute(
        "UPDATE club_challenges SET status = 'cancelled' WHERE club_id = ? AND CAST(creator AS TEXT) = CAST(? AS TEXT) AND CAST(status AS TEXT) = 'open'",
        (club_id, username))
    conn.execute(
        "UPDATE club_invites SET status = 'cancelled' WHERE club_id = ? AND (CAST(inviter AS TEXT) = CAST(? AS TEXT) OR CAST(invitee AS TEXT) = CAST(? AS TEXT)) AND CAST(status AS TEXT) = 'pending'",
        (club_id, username, username))
    conn.execute(
        "UPDATE club_join_requests SET status = 'cancelled' WHERE club_id = ? AND CAST(username AS TEXT) = CAST(? AS TEXT) AND CAST(status AS TEXT) = 'pending'",
        (club_id, username))


@social_bp.route('/clubs/<int:club_id>/leave', methods=['POST'])
@rate_limit(max_requests=CLUB_LEAVE_RATE_LIMIT, window_seconds=SOCIAL_RATE_WINDOW_SECONDS)
def clubs_leave(club_id):
    """Sai do clube (lider passa a lideranca ou o clube fecha). Acesso: membro do clube, ou o lider
    registrado.
    """
    if not _id_in_range(club_id):
        return jsonify({"error": "Clube não encontrado."}), 404
    data = _json_dict(request.get_json(silent=True))  # Beta 96: corpo nao-objeto nao e 500
    username = session.get('username') or ''
    if not username:
        return jsonify({"error": "Não autenticado."}), 401

    with get_db() as conn:
        conn.execute("BEGIN IMMEDIATE")
        c_row = conn.execute("SELECT leader FROM clubs WHERE id = ?", (club_id,)).fetchone()
        if not c_row:
            return jsonify({"error": "Clube não encontrado."}), 404
        # Beta 106 (300#87): líder em BLOB não casava a comparação e caía
        # no ramo comum (saía sem sucessão, sem transferir o cargo); e
        # não-membro recebia "Você saiu do clube." sem estar no clube.
        # O líder sem linha de membro (legado) ainda pode sair — sucessão
        # ou exclusão valem pelo cargo gravado no clube.
        leader = _as_text(c_row['leader'])
        member_row = conn.execute(
            "SELECT 1 FROM club_members WHERE club_id = ? AND CAST(username AS TEXT) = CAST(? AS TEXT)",
            (club_id, username)).fetchone()
        if not member_row and leader != username:
            return jsonify({"error": "Você não é membro deste clube."}), 404
        # Beta 106 (300#84): sair cancela os itens abertos do membro.
        _club_cancel_member_open_items(conn, club_id, username)
        if leader == username:
            # Beta 71: sucessão pela hierarquia (vice, colíder, mais antigo).
            # Beta 133 (500#276): sucessor precisa ter conta (JOIN users,
            # como no reset); membro fantasma nao herda a lideranca —
            # sem sucessor real o clube apaga, nao fica orfao. role e
            # joined_at com CAST (BLOB nao ordenava pela hierarquia).
            next_leader = conn.execute(
                "SELECT cm.username AS username FROM club_members cm "
                "JOIN users u ON CAST(u.username AS TEXT) = CAST(cm.username AS TEXT) "
                "WHERE cm.club_id = ? AND CAST(cm.username AS TEXT) != CAST(? AS TEXT) "
                "ORDER BY CASE CAST(cm.role AS TEXT) WHEN 'vice' THEN 0 WHEN 'coleader' THEN 1 ELSE 2 END, "
                "CASE WHEN cm.joined_at IS NULL THEN 1 ELSE 0 END, "  # Ciclo 10: sucessor igual ao user.py (NULL por ultimo; SQLite coroava o NULL)
                "CAST(cm.joined_at AS TEXT) ASC, CAST(cm.username AS TEXT) ASC LIMIT 1",
                (club_id, username)
            ).fetchone()
            if next_leader:
                conn.execute("UPDATE clubs SET leader = ? WHERE id = ?", (_as_text(next_leader['username']), club_id))
                conn.execute("UPDATE club_members SET role = 'leader' WHERE club_id = ? AND CAST(username AS TEXT) = CAST(? AS TEXT)", (club_id, _as_text(next_leader['username'])))
                conn.execute("DELETE FROM club_members WHERE club_id = ? AND CAST(username AS TEXT) = CAST(? AS TEXT)", (club_id, username))
                conn.execute(
                    "UPDATE clubs SET featured_member = '' WHERE id = ? AND CAST(featured_member AS TEXT) = CAST(? AS TEXT)",
                    (club_id, username))
                recalc_club_member_count(conn, club_id)  # Beta 137 (300#93)
                # Beta 140 (500#286): auditoria da saida do lider —
                # sucessao (transfer, detail = novo lider, como na
                # transferencia manual) e a saida em si (leave).
                _club_event(conn, club_id, username, 'transfer',
                            _as_text(next_leader['username']))
                _club_event(conn, club_id, username, 'leave')
            else:
                # Beta 72: apagar o clube apaga também guerras (e elenco/
                # partidas/mensagens delas), votos, RSVPs e reações — nada
                # órfão apontando para um clube que não existe mais.
                delete_club_completely(conn, club_id)  # Beta 137 (300#88)
        else:
            conn.execute("DELETE FROM club_members WHERE club_id = ? AND CAST(username AS TEXT) = CAST(? AS TEXT)", (club_id, username))
            # Beta 72: destaque que saiu não trava as próximas settings.
            conn.execute(
                "UPDATE clubs SET featured_member = '' WHERE id = ? AND CAST(featured_member AS TEXT) = CAST(? AS TEXT)",
                (club_id, username))
            recalc_club_member_count(conn, club_id)  # Beta 137 (300#93)
            # Beta 140 (500#286): saida auditada (antes so join tinha
            # evento; sair era invisivel no historico do clube).
            _club_event(conn, club_id, username, 'leave')

    return jsonify({"success": True, "message": "Você saiu do clube."})


@social_bp.route('/clubs/<int:club_id>/delete', methods=['POST'])
@rate_limit(max_requests=CLUB_DELETE_RATE_LIMIT,
            window_seconds=SOCIAL_RATE_WINDOW_SECONDS)
def clubs_delete(club_id):
    """Excluir o clube para sempre (Beta 346, pedido do Gabriel:
    "não existe uma opção de deletar o clã"). Acesso: somente o
    líder registrado em clubs.leader — vice/colíder/membro/estranho
    não excluem (oficial não é dono). Confirmação forte: digitar o
    nome exato do clube, conferido aqui no servidor (o front pede
    em 2 passos, sem senha — decisão do criativo aprovada).

    Guerra pendente/ativa bloqueia (409): excluir no meio da guerra
    ou daria vitória/troféu ao rival sem jogar, ou apagaria o
    placar já pontuado dos dois lados. O líder cancela a pendente
    ou encerra/rende a ativa antes. Guerra vencida pelo relógio é
    sincronizada antes da conferência e não bloqueia.

    A limpeza é delete_club_completely (helper único): membros,
    chat/reações/fixadas, desafios, pedidos, bans, feed, enquetes/
    votos, eventos/RSVPs, seguidores, convites, torneios, ledger
    de XP e guerras encerradas com filhos. Perfil de ninguém é
    tocado: membro só volta a sem-clube (moedas, rating, conquistas,
    diplomas, missões e vitrine intactos) e partidas já jogadas
    ficam no histórico pessoal. Tudo numa transação (BEGIN
    IMMEDIATE); repetir a exclusão devolve 404 sem efeito novo
    (idempotente no estado). Auditoria fora do clube:
    security_events 'club_deleted', sem nome do clube nem PII.
    Sem aviso aos membros: a caixa de avisos é uma UNION de itens
    acionáveis (amizade/presente/desafio), não há sistema genérico
    de notificação reaproveitável — inventar um ficou fora."""
    if not _id_in_range(club_id):
        return jsonify({"error": "Clube não encontrado."}), 404
    data = _json_dict(request.get_json(silent=True))
    username = session.get('username') or ''
    if not username:
        return jsonify({"error": "Não autenticado."}), 401
    confirmation = data.get('confirmation')
    if not isinstance(confirmation, str):
        return jsonify({
            "error": "Digite o nome exato do clube para confirmar "
                     "a exclusão."}), 400
    with get_db() as conn:
        conn.execute("BEGIN IMMEDIATE")
        club = conn.execute(
            "SELECT id, name, leader FROM clubs WHERE id = ?",
            (club_id,)).fetchone()
        if not club:
            return jsonify({"error": "Clube não encontrado."}), 404
        # Dono = líder registrado (BLOB decodifica, como no leave).
        # Líder legado sem linha em club_members também exclui;
        # cargo 'leader' divergente do registro não exclui.
        if _as_text(club['leader']) != username:
            return jsonify({
                "error": "Somente o líder pode excluir o clube."}), 403
        club_name = unicodedata.normalize(
            'NFC', _as_text(club['name']).strip())
        if unicodedata.normalize(
                'NFC', confirmation.strip()) != club_name:
            return jsonify({
                "error": "Digite o nome exato do clube para confirmar "
                         "a exclusão."}), 400
        _club_sync_club_wars(conn, (club_id,))
        busy_war = conn.execute(
            "SELECT id FROM club_wars "
            "WHERE CAST(status AS TEXT) IN ('pending', 'active') "
            "AND (CAST(club_a AS INTEGER) = ? "
            "OR CAST(club_b AS INTEGER) = ?) LIMIT 1",
            (club_id, club_id)).fetchone()
        if busy_war:
            return jsonify({
                "error": "Não dá para excluir o clube com guerra "
                         "pendente ou ativa. Cancele ou encerre a "
                         "guerra antes."}), 409
        members_removed = conn.execute(
            "SELECT COUNT(*) AS n FROM club_members "
            "WHERE CAST(club_id AS INTEGER) = CAST(? AS INTEGER)",
            (club_id,)).fetchone()['n']
        delete_club_completely(conn, club_id)
        record_security_event('club_deleted', username=username,
                              conn=conn)
    return jsonify({"success": True, "deleted_club_id": club_id,
                    "members_removed": _safe_int(members_removed, 0),
                    "message": "Clube excluído."})


@social_bp.route('/challenges/direct/cancel', methods=['POST'])
@rate_limit(max_requests=15, window_seconds=60)
def cancel_direct_challenge():
    """Cancela desafio direto pendente enviado. Acesso: logado remetente do desafio."""
    sender = session.get('username')
    data = _json_dict(request.get_json(silent=True))  # Beta 96: corpo nao-objeto nao e 500
    challenge_id = parse_bounded_integer(data.get('challenge_id'), 1, 2_147_483_647)
    if not sender or challenge_id is None:
        return jsonify({"error": "Convite inválido."}), 400
    with get_db() as conn:
        updated = conn.execute(
            "UPDATE direct_challenges SET status = 'cancelled', responded_at = CURRENT_TIMESTAMP "
            "WHERE id = ? AND CAST(sender AS TEXT) = CAST(? AS TEXT) AND CAST(status AS TEXT) = 'pending'", (challenge_id, sender))
        if updated.rowcount != 1:
            return jsonify({"error": "Convite não encontrado ou já respondido."}), 404
    return jsonify({"success": True})


@social_bp.route('/friends/remove', methods=['POST'])
@rate_limit(max_requests=FRIEND_ACTION_RATE_LIMIT, window_seconds=SOCIAL_RATE_WINDOW_SECONDS)
def remove_friend():
    """Remove amizade e cancela pedido pendente entre os dois. Acesso: logado parte da
    amizade/pedido.
    """
    username = session.get('username')
    data = _json_dict(request.get_json(silent=True))  # Beta 96: corpo nao-objeto nao e 500
    friend = _text_field(data.get('friend', '')).strip()
    if not username or not friend:
        return jsonify({"error": "Amigo inválido."}), 400
    with get_db() as conn:
        # Beta 128 (500#259): caixa trocada remove a amizade real;
        # sem linha apagada, 404 em vez de sucesso falso.
        friend = _canonical_username(conn, friend)
        _lock_social_pair(conn, username, friend)  # Beta 298
        removed = conn.execute(
            # Beta 117 (500#254): remover tambem cancela pedido pendente.
            "DELETE FROM friend_requests WHERE CAST(status AS TEXT) IN ('accepted', 'pending') AND "
            "((CAST(sender AS TEXT) = CAST(? AS TEXT) AND CAST(recipient AS TEXT) = CAST(? AS TEXT)) OR (CAST(sender AS TEXT) = CAST(? AS TEXT) AND CAST(recipient AS TEXT) = CAST(? AS TEXT)))",
            (username, friend, friend, username))
        if removed.rowcount < 1:
            return jsonify({"error": "Amizade não encontrada."}), 404
    return jsonify({"success": True})


# Beta 147 (500#265): bloqueio social no backend. Bloquear desfaz a
# amizade e cancela pedidos/desafios pendentes do par na mesma
# transacao; DM, pedido de amizade e desafio direto conferem o
# bloqueio (block_between) e o chat da partida esconde o bloqueado.
# Respostas reusam erros genericos existentes: quem foi bloqueado nao
# descobre o bloqueio pela resposta, e nenhum texto novo entra sem os
# 7 idiomas. Botao na tela e outra frente.


@social_bp.route('/users/block', methods=['POST'])
@rate_limit(max_requests=USER_BLOCK_ACTION_RATE_LIMIT, window_seconds=SOCIAL_RATE_WINDOW_SECONDS)
def block_user():
    """Bloqueia um jogador e desfaz amizade/pedidos entre os dois. Acesso: logado (so o proprio
    bloqueio).
    """
    username = session.get('username')
    data = _json_dict(request.get_json(silent=True))  # Beta 96: corpo nao-objeto nao e 500
    target = _text_field(data.get('username', '')).strip()
    if not username:
        return jsonify({"error": "Não autenticado."}), 401
    if not target:
        return jsonify({"error": "Dados inválidos."}), 400
    with get_db() as conn:
        target = _canonical_username(conn, target)  # Beta 128 (500#259)
        _lock_social_pair(conn, username, target)  # Beta 298: mesma trava dos POSTs do par
        if target == username:
            return jsonify({"error": "Dados inválidos."}), 400
        if not conn.execute(
                "SELECT 1 FROM users WHERE CAST(username AS TEXT) = CAST(? AS TEXT)",
                (target,)).fetchone():
            return jsonify({"error": "Usuário não encontrado."}), 404
        if block_between(conn, username, target) != 'out':
            total = conn.execute(
                "SELECT COUNT(*) AS n FROM user_blocks "
                "WHERE CAST(blocker AS TEXT) = CAST(? AS TEXT)",
                (username,)).fetchone()['n']
            if _safe_int(total, 0) >= USER_BLOCKS_MAX:
                return jsonify({"error": "Muitas requisições em curto intervalo. Aguarde alguns instantes."}), 429
            conn.execute(
                "INSERT OR IGNORE INTO user_blocks (blocker, blocked) VALUES (?, ?)",
                (username, target))
        # Amizade/pedidos e desafios pendentes do par morrem junto:
        # bloquear nao deixa canal aberto esperando aceite.
        conn.execute(
            "DELETE FROM friend_requests WHERE "
            "((CAST(sender AS TEXT) = CAST(? AS TEXT) AND CAST(recipient AS TEXT) = CAST(? AS TEXT)) "
            "OR (CAST(sender AS TEXT) = CAST(? AS TEXT) AND CAST(recipient AS TEXT) = CAST(? AS TEXT)))",
            (username, target, target, username))
        conn.execute(
            "UPDATE direct_challenges SET status = 'declined', "
            "responded_at = CURRENT_TIMESTAMP "
            "WHERE CAST(status AS TEXT) = 'pending' AND "
            "((CAST(sender AS TEXT) = CAST(? AS TEXT) AND CAST(recipient AS TEXT) = CAST(? AS TEXT)) "
            "OR (CAST(sender AS TEXT) = CAST(? AS TEXT) AND CAST(recipient AS TEXT) = CAST(? AS TEXT)))",
            (username, target, target, username))
        # Ciclo 14 (adversarial P3): revanche pendente do par
        # tambem morre no bloqueio (molde do desafio direto
        # acima, os dois sentidos) — antes seguia na caixa de
        # quem bloqueou ate expirar/recusar, com aceite barrado
        # por 404 generico. Pedido de entrada em clube NAO e
        # apagado aqui: e do clube, terceiro oficial sem
        # bloqueio segue vendo/respondendo; some so da lista de
        # quem bloqueou (filtro no detalhe).
        conn.execute(
            "UPDATE rematch_requests SET status = 'declined', "
            "responded_at = CURRENT_TIMESTAMP "
            "WHERE CAST(status AS TEXT) = 'pending' AND "
            "((CAST(requester AS TEXT) = CAST(? AS TEXT) AND CAST(opponent AS TEXT) = CAST(? AS TEXT)) "
            "OR (CAST(requester AS TEXT) = CAST(? AS TEXT) AND CAST(opponent AS TEXT) = CAST(? AS TEXT)))",
            (username, target, target, username))
        # Ciclo 12 (adversarial P3): presente pendente de quem foi
        # bloqueado tambem morre no bloqueio (molde do desafio direto
        # acima), com estorno ao remetente 1x pela reivindicacao.
        # So o sentido destinatario=quem bloqueou: presente que quem
        # bloqueou ENVIOU segue pendente p/ o outro lado, que nao
        # bloqueou ninguem e nao perde o presente.
        for _gift in conn.execute(
                "SELECT id, sender, item_id, item_price, fee "
                "FROM gift_requests "
                "WHERE CAST(status AS TEXT) = 'pending' "
                "AND CAST(sender AS TEXT) = CAST(? AS TEXT) "
                "AND CAST(recipient AS TEXT) = CAST(? AS TEXT)",
                (target, username)).fetchall():
            _claimed = conn.execute(
                "UPDATE gift_requests SET status = 'declined', "
                "responded_at = CURRENT_TIMESTAMP "
                "WHERE id = ? AND CAST(status AS TEXT) = 'pending'",
                (_gift['id'],))
            if _claimed.rowcount == 1:
                _refund_gift_to_sender(conn, _gift)
    return jsonify({"success": True, "blocked": True})


@social_bp.route('/users/unblock', methods=['POST'])
@rate_limit(max_requests=USER_BLOCK_ACTION_RATE_LIMIT, window_seconds=SOCIAL_RATE_WINDOW_SECONDS)
def unblock_user():
    """Desbloqueia um jogador. Acesso: logado (so o proprio bloqueio; idempotente)."""
    username = session.get('username')
    data = _json_dict(request.get_json(silent=True))  # Beta 96: corpo nao-objeto nao e 500
    target = _text_field(data.get('username', '')).strip()
    if not username:
        return jsonify({"error": "Não autenticado."}), 401
    if not target:
        return jsonify({"error": "Dados inválidos."}), 400
    with get_db() as conn:
        target = _canonical_username(conn, target)  # Beta 128 (500#259)
        # So o proprio bloqueio sai; desbloquear quem nao estava
        # bloqueado e sucesso idempotente, sem revelar nada.
        conn.execute(
            "DELETE FROM user_blocks WHERE CAST(blocker AS TEXT) = CAST(? AS TEXT) "
            "AND CAST(blocked AS TEXT) = CAST(? AS TEXT)",
            (username, target))
    return jsonify({"success": True, "blocked": False})


@social_bp.route('/users/blocked', methods=['GET'])
@rate_limit(max_requests=PRIVACY_LIST_RATE_LIMIT, window_seconds=SOCIAL_RATE_WINDOW_SECONDS)
def list_blocked_users():
    """Lista quem a conta bloqueou. Acesso: logado (so a propria lista)."""
    username = session.get('username')
    if not username:
        return jsonify({"error": "Não autenticado."}), 401
    with get_db() as conn:
        rows = conn.execute(
            "SELECT blocked FROM user_blocks "
            "WHERE CAST(blocker AS TEXT) = CAST(? AS TEXT) "
            "ORDER BY CAST(created_at AS TEXT) ASC, CAST(blocked AS TEXT) ASC "
            "LIMIT ?", (username, USER_BLOCKS_MAX)).fetchall()
        _ids = player_identities(conn, [r['blocked'] for r in rows])
    return jsonify({"blocked": [_as_text(r['blocked']) for r in rows],
                    # Beta 294: nome/capa atuais p/ a lista da tela.
                    "blocked_details": [{
                        "username": _as_text(r['blocked']),
                        "display_name": display_name_of(_ids, r['blocked']),
                        "active_banner": banner_of(_ids, r['blocked']),
                    } for r in rows]})


# Beta 148 (500#244): opt-out de desafio direto. Preferencia
# persistida na conta (users.direct_challenges_opt_out); o envio
# confere no servidor e responde o 404 generico de offline, sem
# revelar a escolha. Ligar o opt-out expira os convites pendentes
# recebidos na mesma transacao (nada esperando aceite furando a
# preferencia nova). Erros novos levam error_code estavel p/ o
# cliente traduzir (mesmo padrao do analysis_busy da Beta 147).
@social_bp.route('/challenges/direct/opt-out', methods=['GET'])
@rate_limit(max_requests=PRIVACY_PREFERENCE_READ_RATE_LIMIT, window_seconds=SOCIAL_RATE_WINDOW_SECONDS)
def get_direct_challenge_opt_out():
    """Le a preferencia de nao receber desafios diretos. Acesso: logado (so a propria conta)."""
    username = session.get('username')
    if not username:
        return jsonify({"error": "Não autenticado.",
                        "error_code": "not_authenticated"}), 401
    with get_db() as conn:
        row = conn.execute(
            "SELECT direct_challenges_opt_out FROM users "
            "WHERE CAST(username AS TEXT) = CAST(? AS TEXT)",
            (username,)).fetchone()
    if not row:
        return jsonify({"error": "Conta não encontrada.",
                        "error_code": "account_not_found"}), 404
    return jsonify({"opt_out": direct_challenges_opted_out_value(
        row['direct_challenges_opt_out'])})


@social_bp.route('/challenges/direct/opt-out', methods=['POST'])
@rate_limit(max_requests=PRIVACY_PREFERENCE_WRITE_RATE_LIMIT, window_seconds=SOCIAL_RATE_WINDOW_SECONDS)
def set_direct_challenge_opt_out():
    """Grava a preferencia de desafios diretos; ligar expira convites pendentes. Acesso: logado (so
    a propria conta).
    """
    username = session.get('username')
    data = _json_dict(request.get_json(silent=True))  # Beta 96: corpo nao-objeto nao e 500
    if not username:
        return jsonify({"error": "Não autenticado.",
                        "error_code": "not_authenticated"}), 401
    # So bool de verdade e so o campo conhecido: 'true'/1/typo nao
    # vira preferencia gravada (mesma regra do /respond e settings).
    if set(data) != {'opt_out'} or not isinstance(data.get('opt_out'), bool):
        return jsonify({"error": "Dados inválidos.",
                        "error_code": "invalid_data"}), 400
    opt_out = data['opt_out']
    with get_db() as conn:
        # Beta 298: trava do destinatario — atomico com o envio de
        # desafio novo p/ esta conta (que toma a mesma trava), sem
        # janela p/ convite nascer depois da recusa e sem travar o
        # resto do servidor.
        begin_scoped_transaction(conn, f"direct-challenge-recipient:{username}")
        updated = conn.execute(
            "UPDATE users SET direct_challenges_opt_out = ? "
            "WHERE CAST(username AS TEXT) = CAST(? AS TEXT)",
            (1 if opt_out else 0, username))
        if updated.rowcount != 1:
            return jsonify({"error": "Conta não encontrada.",
                            "error_code": "account_not_found"}), 404
        if opt_out:
            # 'expired', nao 'declined': recusa pessoal dispara o
            # cooldown de 10 min do remetente (Beta 121); opt-out nao
            # e recusa da pessoa, e desligar a preferencia nao pode
            # deixar o remetente travado no cooldown.
            conn.execute(
                "UPDATE direct_challenges SET status = 'expired', "
                "responded_at = CURRENT_TIMESTAMP "
                "WHERE CAST(status AS TEXT) = 'pending' "
                "AND CAST(recipient AS TEXT) = CAST(? AS TEXT)",
                (username,))
    return jsonify({"success": True, "opt_out": opt_out})


# Beta 149 (500#263): presenca invisivel. Preferencia persistida na
# conta (users.presence_invisible); com ela ligada, ranking, busca,
# amigos, clube e perfil mostram offline e o desafio direto responde
# o 404 de offline, sem revelar a escolha. A presenca interna segue
# viva (fila/partida nao quebram). Ligar expira os convites diretos
# pendentes recebidos, como o opt-out: nada esperando aceite furando
# a aparencia nova. Botao na tela e outra frente.
@social_bp.route('/presence/invisible', methods=['GET'])
@rate_limit(max_requests=PRIVACY_PREFERENCE_READ_RATE_LIMIT, window_seconds=SOCIAL_RATE_WINDOW_SECONDS)
def get_presence_invisible():
    """Le a preferencia de presenca invisivel. Acesso: logado (so a propria conta)."""
    username = session.get('username')
    if not username:
        return jsonify({"error": "Não autenticado.",
                        "error_code": "not_authenticated"}), 401
    with get_db() as conn:
        row = conn.execute(
            "SELECT presence_invisible FROM users "
            "WHERE CAST(username AS TEXT) = CAST(? AS TEXT)",
            (username,)).fetchone()
    if not row:
        return jsonify({"error": "Conta não encontrada.",
                        "error_code": "account_not_found"}), 404
    return jsonify({"invisible": presence_invisible_value(
        row['presence_invisible'])})


@social_bp.route('/presence/invisible', methods=['POST'])
@rate_limit(max_requests=PRIVACY_PREFERENCE_WRITE_RATE_LIMIT, window_seconds=SOCIAL_RATE_WINDOW_SECONDS)
def set_presence_invisible():
    """Grava a presenca invisivel; ligar expira convites diretos pendentes. Acesso: logado (so a
    propria conta).
    """
    username = session.get('username')
    data = _json_dict(request.get_json(silent=True))  # Beta 96: corpo nao-objeto nao e 500
    if not username:
        return jsonify({"error": "Não autenticado.",
                        "error_code": "not_authenticated"}), 401
    # So bool de verdade e so o campo conhecido, como o opt-out.
    if set(data) != {'invisible'} or not isinstance(
            data.get('invisible'), bool):
        return jsonify({"error": "Dados inválidos.",
                        "error_code": "invalid_data"}), 400
    invisible = data['invisible']
    with get_db() as conn:
        # Beta 298: trava do destinatario (ver opt-out).
        begin_scoped_transaction(conn, f"direct-challenge-recipient:{username}")
        updated = conn.execute(
            "UPDATE users SET presence_invisible = ? "
            "WHERE CAST(username AS TEXT) = CAST(? AS TEXT)",
            (1 if invisible else 0, username))
        if updated.rowcount != 1:
            return jsonify({"error": "Conta não encontrada.",
                            "error_code": "account_not_found"}), 404
        if invisible:
            conn.execute(
                "UPDATE direct_challenges SET status = 'expired', "
                "responded_at = CURRENT_TIMESTAMP "
                "WHERE CAST(status AS TEXT) = 'pending' "
                "AND CAST(recipient AS TEXT) = CAST(? AS TEXT)",
                (username,))
    return jsonify({"success": True, "invisible": invisible})


# Beta 148 (500#147): mute do chat da partida no backend. Silenciar
# e so leitura: as mensagens do silenciado somem do chat da partida
# p/ quem silenciou (filtro no GET em blueprints/game.py); amizade,
# DM e desafio nao mudam (isso e o bloqueio, Beta 147) e quem foi
# silenciado nao recebe sinal nenhum. Teto e idempotencia espelham
# o bloqueio; botao na tela e outra frente.


@social_bp.route('/users/mute', methods=['POST'])
@rate_limit(max_requests=USER_MUTE_ACTION_RATE_LIMIT, window_seconds=SOCIAL_RATE_WINDOW_SECONDS)
def mute_user():
    """Silencia um jogador para a propria conta (chat e mensagens). Acesso: logado (so o proprio
    mute).
    """
    username = session.get('username')
    data = _json_dict(request.get_json(silent=True))  # Beta 96: corpo nao-objeto nao e 500
    target = _text_field(data.get('username', '')).strip()
    if not username:
        return jsonify({"error": "Não autenticado.",
                        "error_code": "not_authenticated"}), 401
    if not target:
        return jsonify({"error": "Dados inválidos.",
                        "error_code": "invalid_data"}), 400
    with get_db() as conn:
        conn.execute("BEGIN IMMEDIATE")
        target = _canonical_username(conn, target)  # Beta 128 (500#259)
        if target == username:
            return jsonify({"error": "Dados inválidos.",
                            "error_code": "invalid_data"}), 400
        if not conn.execute(
                "SELECT 1 FROM users WHERE CAST(username AS TEXT) = CAST(? AS TEXT)",
                (target,)).fetchone():
            return jsonify({"error": "Usuário não encontrado.",
                            "error_code": "user_not_found"}), 404
        already = conn.execute(
            "SELECT 1 FROM user_mutes "
            "WHERE CAST(muter AS TEXT) = CAST(? AS TEXT) "
            "AND CAST(muted AS TEXT) = CAST(? AS TEXT)",
            (username, target)).fetchone()
        if not already:
            total = conn.execute(
                "SELECT COUNT(*) AS n FROM user_mutes "
                "WHERE CAST(muter AS TEXT) = CAST(? AS TEXT)",
                (username,)).fetchone()['n']
            if _safe_int(total, 0) >= USER_MUTES_MAX:
                return jsonify({"error": "Muitas requisições em curto intervalo. Aguarde alguns instantes.",
                                "error_code": "rate_limited"}), 429
            conn.execute(
                "INSERT OR IGNORE INTO user_mutes (muter, muted) VALUES (?, ?)",
                (username, target))
    return jsonify({"success": True, "muted": True})


@social_bp.route('/users/unmute', methods=['POST'])
@rate_limit(max_requests=USER_MUTE_ACTION_RATE_LIMIT, window_seconds=SOCIAL_RATE_WINDOW_SECONDS)
def unmute_user():
    """Remove o silencio de um jogador. Acesso: logado (so o proprio mute; idempotente)."""
    username = session.get('username')
    data = _json_dict(request.get_json(silent=True))  # Beta 96: corpo nao-objeto nao e 500
    target = _text_field(data.get('username', '')).strip()
    if not username:
        return jsonify({"error": "Não autenticado.",
                        "error_code": "not_authenticated"}), 401
    if not target:
        return jsonify({"error": "Dados inválidos.",
                        "error_code": "invalid_data"}), 400
    with get_db() as conn:
        target = _canonical_username(conn, target)  # Beta 128 (500#259)
        # So o proprio mute sai; dessilenciar quem nao estava
        # silenciado e sucesso idempotente, sem revelar nada.
        conn.execute(
            "DELETE FROM user_mutes WHERE CAST(muter AS TEXT) = CAST(? AS TEXT) "
            "AND CAST(muted AS TEXT) = CAST(? AS TEXT)",
            (username, target))
    return jsonify({"success": True, "muted": False})


@social_bp.route('/users/muted', methods=['GET'])
@rate_limit(max_requests=PRIVACY_LIST_RATE_LIMIT, window_seconds=SOCIAL_RATE_WINDOW_SECONDS)
def list_muted_users():
    """Lista quem a conta silenciou. Acesso: logado (so a propria lista)."""
    username = session.get('username')
    if not username:
        return jsonify({"error": "Não autenticado.",
                        "error_code": "not_authenticated"}), 401
    with get_db() as conn:
        rows = conn.execute(
            "SELECT muted FROM user_mutes "
            "WHERE CAST(muter AS TEXT) = CAST(? AS TEXT) "
            "ORDER BY CAST(created_at AS TEXT) ASC, CAST(muted AS TEXT) ASC "
            "LIMIT ?", (username, USER_MUTES_MAX)).fetchall()
        _ids = player_identities(conn, [r['muted'] for r in rows])
    return jsonify({"muted": [_as_text(r['muted']) for r in rows],
                    # Beta 294: idem bloqueados.
                    "muted_details": [{
                        "username": _as_text(r['muted']),
                        "display_name": display_name_of(_ids, r['muted']),
                        "active_banner": banner_of(_ids, r['muted']),
                    } for r in rows]})


@social_bp.route('/clubs/<int:club_id>/cancel_challenge', methods=['POST'])
@rate_limit(max_requests=CLUB_CHALLENGE_RATE_LIMIT, window_seconds=SOCIAL_RATE_WINDOW_SECONDS)
def clubs_cancel_challenge(club_id):
    """Cancela desafio interno ainda aberto. Acesso: logado criador do desafio."""
    if not _id_in_range(club_id):
        return jsonify({"error": "Clube não encontrado."}), 404
    username = session.get('username') or ''
    data = _json_dict(request.get_json(silent=True))  # Beta 96: corpo nao-objeto nao e 500
    challenge_id = parse_bounded_integer(data.get('challenge_id'), 1, 2_147_483_647)
    if not username or challenge_id is None:
        return jsonify({"error": "Dados inválidos."}), 400
    with get_db() as conn:
        updated = conn.execute(
            "UPDATE club_challenges SET status = 'cancelled' WHERE id = ? AND club_id = ? "
            "AND CAST(creator AS TEXT) = CAST(? AS TEXT) AND CAST(status AS TEXT) = 'open'", (challenge_id, club_id, username))
        if updated.rowcount != 1:
            return jsonify({"error": "Desafio não encontrado ou já aceito."}), 404
    return jsonify({"success": True})


# --- Beta 71: upgrade de clubes (cargos, guerras e utilidades) ---
# Cargos em ordem de poder. Toda ação de gestão confere o cargo no servidor;
# o cliente só mostra/esconde botões, nunca decide permissão.
CLUB_ROLE_RANK = {'member': 0, 'coleader': 1, 'vice': 2, 'leader': 3}

# Beta 107 (300#81): teto do payload extra do clube — a lista de membros
# do detalhe já é LIMIT 500, mas o extra devolvia TODOS os membros (até
# 5.000 com upgrade pago). Os agregados (totais, recordes, rankings)
# continuam calculados sobre todos; só a lista devolvida é cortada, com
# o total e o aviso para o cliente.
CLUB_MEMBERS_PAYLOAD_LIMIT = 500
CLUB_OFFICER_ROLES = ('leader', 'vice', 'coleader')
# Beta 161 (500#277): colíder é moderação do dia a dia (textos
# públicos, sigla, brasão, cor, destaque, meta semanal). O que é
# interno ou estrutural — notas da liderança, lista de observação,
# rating mínimo, teto de membros e abrir/fechar recrutamento —
# só líder/vice muda (privacidade/senha já eram assim desde a
# Beta 72). Reenviar o valor atual, como o cliente faz ao salvar
# o formulário inteiro, não conta como mudança e não trava o
# colíder ao editar o resto.
CLUB_SENIOR_ONLY_TEXT_SETTINGS = ('officer_notes', 'watchlist')

# Beta 108 (300#108/#110/#111/#112): tetos das utilidades do clube.
# Antes não havia teto nenhum: convite pendente, enquete aberta, evento
# futuro e torneio ativo acumulavam sem limite (spam da liderança e
# payload/poll cada vez mais pesados), e a lista de convites do jogador
# escondia os antigos atrás de um LIMIT 20. Os tetos abaixo são folgados
# para o uso real e só barram o acúmulo abusivo/legado.
CLUB_PENDING_INVITES_LIMIT = 50      # convites pendentes por clube
CLUB_MY_INVITES_LIMIT = 50           # convites listados para o jogador
CLUB_OPEN_POLLS_LIMIT = 5            # enquetes abertas por clube
CLUB_POLL_MAX_AGE_DAYS = 30          # enquete aberta expira em 30 dias
CLUB_FUTURE_EVENTS_LIMIT = 20        # eventos futuros por clube
CLUB_EVENT_MAX_AHEAD_DAYS = 366      # evento no máximo ~1 ano à frente
CLUB_EVENT_GOING_PAYLOAD_LIMIT = 100  # nomes de RSVP no payload (+ total)
CLUB_ACTIVE_TOURNAMENTS_LIMIT = 3    # torneios ativos por clube


def _club_role_value(raw):
    """Ciclo 4: saneamento unico do cargo ja lido (regra do
    _club_role sem reler club_members)."""
    # Beta 99: cargo corrompido (BLOB/texto estranho) vale 'member' —
    # antes o líder com role BLOB tinha rank 0 e o vice o expulsava.
    role = _as_text(raw)
    return role if role in CLUB_ROLE_RANK else 'member'


def _club_role(conn, club_id, username):
    """Cargo do usuário no clube (None se não for membro)."""
    if not username:
        return None
    row = conn.execute(
        "SELECT role FROM club_members WHERE club_id = ? AND CAST(username AS TEXT) = CAST(? AS TEXT)",
        (club_id, username)).fetchone()
    if not row:
        return None
    return _club_role_value(row['role'])


def _club_is_officer(role):
    return role in CLUB_OFFICER_ROLES


def _club_event(conn, club_id, actor, kind, detail=''):
    """Feed/auditoria do clube: uma linha por acontecimento relevante."""
    # Beta 108 (300#103): detail/actor vindos do banco podem ser BLOB
    # (ex.: nome do clube adversário na declaração de guerra) e o
    # str(bytes) gravava "b'Clube X'" no feed para sempre. Decodifica
    # com _as_text como o resto do payload do clube.
    inserted = conn.execute(
        "INSERT INTO club_events (club_id, actor, kind, detail) VALUES (?, ?, ?, ?)",
        (club_id, _as_text(actor), _as_text(kind), _as_text(detail)[:CLUB_EVENT_DETAIL_MAX_CHARS]))
    # Beta 142 (500#306): retencao do feed — evento com mais de 180
    # dias sai na proxima escrita do clube, EXCETO 'join', que e o
    # livro-razao anti-farm do XP de entrada (apagar rearmaria o
    # farm sair/voltar). Os demais usos (check-in/doacao/upgrade/
    # XP diario) olham so hoje/semana. Data ilegivel nao e apagada
    # aqui (fail-closed p/ auditoria), so a vencida de verdade.
    conn.execute(
        "DELETE FROM club_events WHERE club_id = ? "
        "AND COALESCE(CAST(kind AS TEXT), '') != 'join' "
        "AND datetime(CAST(created_at AS TEXT)) IS NOT NULL "
        f"AND datetime(CAST(created_at AS TEXT)) < datetime('now', '-{CLUB_EVENT_RETENTION_DAYS} days')",
        (club_id,))
    # Beta 146 (500#328): devolve o id p/ a marca do livro-razao de
    # doacao/upgrade ser a mesma do backfill ('donate-event:{id}').
    return inserted.lastrowid


def _club_xp(conn, club_id, amount):
    """XP do clube sobe de forma atômica (sem leitura prévia)."""
    if amount:
        # Beta 72: COALESCE para xp NULL/corrompido não travar em NULL.
        # Ciclo 10: clamp int4 (idem moedas).
        conn.execute("UPDATE clubs SET xp = CASE WHEN COALESCE(CAST(xp AS INTEGER), 0) > 2147483647 - ? THEN 2147483647 ELSE COALESCE(CAST(xp AS INTEGER), 0) + ? END WHERE id = ?",
                     (int(amount), int(amount), club_id))


def _club_join_xp(conn, club_id, username):
    """Beta 72: XP de entrada só uma vez por usuário/clube (sair e voltar
    não farma); o histórico em club_events é o registro da primeira vez.

    Beta 146 (500#328): a marca tambem vai p/ o livro-razao, que a
    purga de reset/exclusao nao apaga — sem ele, reiniciar a conta,
    voltar ao clube e ganhar os +5 de novo era farm infinito. A
    conferencia olha os dois (evento antigo sem marca e marca sem
    evento, pos-purga, barram igual)."""
    key = club_xp_ledger_key('join', club_id, _as_text(username).casefold())
    seen = club_xp_ledger_seen(conn, key) or conn.execute(
        # Beta 116 (S5): CAST casa actor/kind em BLOB (XP repetível).
        "SELECT 1 FROM club_events WHERE club_id = ? AND CAST(actor AS TEXT) = ? "
        "AND CAST(kind AS TEXT) = 'join' LIMIT 1",
        (club_id, username)).fetchone()
    if not seen:
        _club_xp(conn, club_id, CLUB_JOIN_XP)
    club_xp_ledger_record(conn, key, club_id, 'join', '', CLUB_JOIN_XP)


def _club_daily_xp(conn, club_id, kind):
    """Beta 72: enquete/evento/torneio dão +5 XP só na 1ª criação do dia
    por clube e por tipo (o evento em club_events marca a criação).

    Beta 146 (500#328): idem livro-razao — apagar o evento do autor
    no reset nao rearma o XP diario do clube."""
    import datetime
    today = _utcnow_naive().strftime('%Y-%m-%d')
    key = club_xp_ledger_key('daily', club_id, kind, today)
    seen = club_xp_ledger_seen(conn, key) or conn.execute(
        # Beta 116 (S5): CAST casa kind/created_at em BLOB (XP repetível).
        "SELECT 1 FROM club_events WHERE club_id = ? AND CAST(kind AS TEXT) = ? "
        "AND substr(CAST(created_at AS TEXT), 1, 10) = ? LIMIT 1",
        (club_id, kind, today)).fetchone()
    if not seen:
        _club_xp(conn, club_id, CLUB_DAILY_CREATION_XP)
    club_xp_ledger_record(conn, key, club_id, kind, today,
                          CLUB_DAILY_CREATION_XP)


def _club_week_bounds(now=None):
    """Beta 72: semana-calendário corrente (segunda a domingo, UTC)."""
    import datetime
    now = now or _utcnow_naive()
    monday = (now - datetime.timedelta(days=now.weekday())).replace(
        hour=0, minute=0, second=0, microsecond=0)
    fmt = '%Y-%m-%d %H:%M:%S'
    return monday.strftime(fmt), (monday + datetime.timedelta(days=7)).strftime(fmt)


def _club_week_key(now):
    """Beta 79: chave anti-duplo-claim da meta semanal pela data da
    segunda-feira da semana-calendário. A chave antiga ('%Y-%W') trocava
    no dia 1º de janeiro no meio da semana seg–dom (2026-W52 na
    segunda 28/12/2026, 2027-W00 na sexta 01/01/2027) e a meta era
    resgatável duas vezes na virada do ano."""
    import datetime as _dt  # mesmo padrão local de _club_week_bounds
    return (now - _dt.timedelta(days=now.weekday())).strftime('%Y-%m-%d')


def _club_week_games(conn, club_id):
    """Beta 72: partidas PvP (dois humanos) dos membros na semana corrente.

    Conta participações (partida entre dois membros conta para os dois),
    como o placar exibido já fazia — só que sem bot e sem janela móvel.
    """
    start, end = _club_week_bounds()
    # Beta 125: partida/membro/usuario gemeo TEXT+BLOB contava a mesma
    # participacao varias vezes e pagava a meta semanal sem jogar.
    # Conta pares distintos (partida, membro) decodificados.
    row = conn.execute("""
        SELECT COUNT(*) AS n FROM (
            SELECT DISTINCT CAST(g.id AS TEXT) AS gid,
                   CAST(cm.username AS TEXT) AS member
            FROM games g
            JOIN club_members cm ON cm.club_id = ?
                 AND (CAST(cm.username AS TEXT) = CAST(g.white_user AS TEXT)
                      OR CAST(cm.username AS TEXT) = CAST(g.black_user AS TEXT))
            WHERE CAST(g.game_type AS TEXT) = 'pvp'
              AND CAST(g.winner AS TEXT) IN ('white', 'black', 'draw')
              AND CAST(g.white_user AS TEXT) != CAST(g.black_user AS TEXT)
              AND CAST(g.updated_at AS TEXT) >= ? AND CAST(g.updated_at AS TEXT) < ?
              AND EXISTS (SELECT 1 FROM users w
                          WHERE CAST(w.username AS TEXT) = CAST(g.white_user AS TEXT))
              AND EXISTS (SELECT 1 FROM users b
                          WHERE CAST(b.username AS TEXT) = CAST(g.black_user AS TEXT))
        ) AS participations
    """, (club_id, start, end)).fetchone()
    return int(row['n'] or 0)


def _club_sync_club_wars(conn, club_ids):
    """Beta 72: expira pendentes >48h e sincroniza ativas dos clubes dados
    (declarar/responder/cancelar não dependem mais de alguém abrir o clube)."""
    # Beta 121: id vindo da linha da guerra pode ser BLOB/texto.
    ids = [c for c in dict.fromkeys(_safe_int(c) for c in club_ids) if _id_in_range(c)]
    if not ids:
        return
    marks = sql_placeholders(len(ids))
    wars = conn.execute(
        f"SELECT {_CLUB_WAR_ROW_COLUMNS} FROM club_wars WHERE CAST(status AS TEXT) IN ('pending', 'active') "
        f"AND (CAST(club_a AS INTEGER) IN ({marks}) OR CAST(club_b AS INTEGER) IN ({marks})) ORDER BY id ASC",
        (*ids, *ids)).fetchall()
    for war in wars:
        _club_sync_war(conn, war)


def _club_level(xp):
    return 1 + max(0, _safe_int(xp)) // CLUB_XP_PER_LEVEL  # Beta 72: xp corrompido não quebra


def _club_level_bonus_slots(xp):
    return min(CLUB_LEVEL_BONUS_SLOTS_CAP,
               (_club_level(xp) - 1) * CLUB_LEVEL_BONUS_SLOTS_PER_LEVEL)


def _club_effective_max_members(xp, max_members):
    base = _safe_int(max_members, CLUB_DEFAULT_MAX_MEMBERS)
    if base < CLUB_MIN_MAX_MEMBERS:
        base = CLUB_DEFAULT_MAX_MEMBERS
    return min(CLUB_MAX_MEMBERS_SANE_CAP,
               base + _club_level_bonus_slots(xp))


def _club_division(trophies):
    """Divisão do clube pelos troféus de guerra."""
    t = _safe_int(trophies)  # Beta 72
    for limit, name in CLUB_DIVISION_THRESHOLDS:
        if t >= limit:
            return name
    return 'Sem divisão'


def _club_new_invite_code(conn):
    """Código de convite curto e único (confere colisão antes de gravar)."""
    for _ in range(CLUB_INVITE_CODE_ATTEMPTS):
        # Beta 72: 10 hex (antes 6, chutável); códigos antigos de 6 já
        # gravados continuam aceitos na entrada (busca é pelo valor exato).
        code = secrets.token_hex(CLUB_INVITE_CODE_BYTES).upper()
        if not conn.execute("SELECT 1 FROM clubs WHERE invite_code = ?", (code,)).fetchone():
            return code
    return secrets.token_hex(CLUB_INVITE_CODE_FALLBACK_BYTES).upper()


def _club_invite_code_state(club, now=None):
    """Beta 160 (500#225): (valido, usos, criado_em) do codigo atual.

    Legado sem carimbo (NULL/'') e valido: a migracao carimba no
    boot e o primeiro uso carimba na rota — a carencia de 30 dias
    comeca na atualizacao, nao quebra codigo ja compartilhado.
    Carimbo podre (texto/BLOB ilegivel, futuro alem de 1 dia de
    folga de relogio) ou contador podre/negativo = invalido
    (fail-closed; a lideranca gira o codigo e resolve). Contador
    NULL e legado zerado; texto numerico legado vale pelo numero.
    """
    import datetime as _dt
    now = now or _utcnow_naive()
    raw_uses = club['invite_code_uses']
    uses = 0 if raw_uses is None else _safe_int(raw_uses, -1)
    if uses < 0 or uses >= CLUB_INVITE_CODE_MAX_USES:
        return False, uses, None
    stamp = _as_text(club['invite_code_created_at']).strip()
    if not stamp:
        return True, uses, None
    created = _club_parse_text(stamp)
    if created is None or created > now + _dt.timedelta(days=1):
        return False, uses, None
    if now >= created + _dt.timedelta(days=CLUB_INVITE_CODE_TTL_DAYS):
        return False, uses, created
    return True, uses, created


def _club_invite_code_uses_remaining(club):
    """Beta 160 (500#225): usos restantes p/ oficial; podre = 0."""
    raw = club['invite_code_uses']
    uses = 0 if raw is None else _safe_int(raw, -1)
    if uses < 0:
        return 0
    return max(0, CLUB_INVITE_CODE_MAX_USES - uses)


def _club_invite_code_expires_text(created):
    """Beta 160 (500#225): vencimento p/ a lideranca ver (ou None)."""
    import datetime as _dt
    if created is None:
        return None
    return (created + _dt.timedelta(
        days=CLUB_INVITE_CODE_TTL_DAYS)).strftime('%Y-%m-%d %H:%M:%S')


def _club_is_muted(member) -> bool:
    # Beta 92: muted_until em BLOB estourava bytes>str (500) e texto inválido
    # ('abc') vencia a comparação lexicográfica para sempre. Só timestamp
    # plausível no formato ISO conta como silêncio ativo.
    if not member:
        return False
    # Beta 116 (S6): muted_until em BLOB era ignorado (silenciado
    # falava); decodifica antes de validar o formato.
    value = _as_text(member['muted_until'])
    if len(value) < 19 or value[4] != '-' or value[13] != ':':
        return False
    return value > _club_now_text()


def _club_now_text():
    import datetime
    return _utcnow_naive().strftime('%Y-%m-%d %H:%M:%S')


def _club_parse_text(value):
    # Beta 123: data em BLOB virava "b'2026-...'" no str() e o parse
    # falhava — guerra ativa com ends_at BLOB valido era cancelada ao
    # abrir o clube. Decodifica como o resto do social (_as_text).
    import datetime
    try:
        return datetime.datetime.strptime(_as_text(value), '%Y-%m-%d %H:%M:%S')
    except ValueError:
        return None


def _club_war_min_plies(status) -> int:
    """Meios-lances minimos p/ a partida pontuar, pelo desfecho."""
    if _as_text(status) in ('resigned', 'aborted'):
        return CLUB_WAR_RESIGN_MIN_PLIES
    return CLUB_WAR_MIN_PLIES


def _club_war_countable_points(white_user, black_user, white_club,
                               black_club, winner_text, per_player):
    """Pontos que a partida rende na guerra, respeitando o teto.

    Beta 143 (500#315): o teto e por jogador, nao por partida. Antes,
    se um lado ja tinha 10 pontuadas, a partida inteira era descartada
    e o adversario (longe do teto) perdia a chance de pontuar contra
    ele. Agora so o jogador no teto nao pontua: vitoria de quem esta
    sob o teto vale 1 mesmo contra quem esta no teto; empate rende
    0,5 so a quem esta sob o teto. Vitoria de quem ja esta no teto
    nao registra nada (nem consome o teto do perdedor nem conta para
    a recompensa da guerra). Devolve (pontos_por_clube, jogadores_que_
    consomem_teto) ou None quando nada pontua.
    """
    # Defesa em profundidade: a consulta de candidatos ja filtra
    # winner valido e clubes distintos, mas o helper nao pode virar
    # vitoria das pretas com winner lixo nem somar empate no mesmo clube.
    if winner_text not in ('white', 'black', 'draw') or white_club == black_club:
        return None
    white_capped = per_player.get(white_user, 0) >= CLUB_WAR_PLAYER_GAME_CAP
    black_capped = per_player.get(black_user, 0) >= CLUB_WAR_PLAYER_GAME_CAP
    if white_capped and black_capped:
        return None
    counted = [user for user, capped in
               ((white_user, white_capped), (black_user, black_capped))
               if not capped]
    if winner_text == 'draw':
        points = {}
        if not white_capped:
            points[white_club] = CLUB_WAR_DRAW_POINTS
        if not black_capped:
            points[black_club] = points.get(black_club, 0.0) + CLUB_WAR_DRAW_POINTS
        return points, counted
    winner_capped = white_capped if winner_text == 'white' else black_capped
    if winner_capped:
        return None
    winner_club = white_club if winner_text == 'white' else black_club
    return {winner_club: CLUB_WAR_WIN_POINTS}, counted


def _club_war_scores(conn, war_id):
    # Beta 124: gemea TEXT+BLOB do mesmo game_id pontuava 2x (PK nao
    # casa os tipos); placar soma uma linha por partida decodificada.
    row = conn.execute(
        "SELECT COALESCE(SUM(a), 0) AS a, COALESCE(SUM(b), 0) AS b, COUNT(*) AS n FROM ("
        "SELECT MAX(points_a) AS a, MAX(points_b) AS b FROM club_war_games "
        "WHERE CAST(war_id AS INTEGER) = ? GROUP BY CAST(game_id AS TEXT)) AS dedup",
        (_safe_int(war_id),)).fetchone()
    return _finite_float(row['a']), _finite_float(row['b']), _safe_int(row['n'])  # Beta 85: placar finito


def _club_finish_war(conn, war, winner_club_id):
    """Encerra a guerra uma única vez e paga troféu/XP só nessa transição."""
    # Beta 121: club_a/club_b/vencedor em BLOB normalizam p/ inteiro —
    # evento/XP/troféu iam p/ o id cru e não casavam clube nenhum.
    winner_club_id = _safe_int(winner_club_id) or None
    war_clubs = (_safe_int(war['club_a']), _safe_int(war['club_b']))
    score_a, score_b, scored = _club_war_scores(conn, war['id'])
    # Beta 72: recompensa só com pelo menos 2 partidas pontuadas. Rendição
    # instantânea (ou prazo vencido quase sem jogar) encerra como
    # cancelamento: sem troféu, sem XP e sem vencedor registrado.
    rewarded = scored >= CLUB_WAR_MIN_SCORED_GAMES
    claimed = conn.execute(
        "UPDATE club_wars SET status = ?, winner_club_id = ?, score_a = ?, score_b = ?, "
        "finished_at = CURRENT_TIMESTAMP WHERE id = ? AND CAST(status AS TEXT) = 'active'",
        ('finished' if rewarded else 'cancelled',
         winner_club_id if rewarded else None,
         score_a, score_b, war['id']))
    if claimed.rowcount != 1:
        return False
    if not rewarded:
        for club_id in war_clubs:  # Beta 121
            _club_event(conn, club_id, '', 'war_cancelled',
                        f"{score_a:g} x {score_b:g}")
        return True
    # Recompensa simples: troféu ao vencedor (amistoso não dá troféu) e XP
    # para os dois clubes, maior para quem venceu; empate paga igual.
    # Beta 289 (500#312): amistoso tambem nao paga XP. Antes so o trofeu
    # era retido e a guerra amistosa pagava os mesmos 50/30/20 de XP da
    # valendo -- rotacionar clubes proprios em amistosos combinados
    # farmava XP sem risco nenhum. Decisao (delegada por Gabriel):
    # amistoso e treino, sem recompensa; quem quer XP joga guerra
    # valendo, que ja tem teto de 1 trofeu + 1 XP por clube/dia.
    # Beta 115: teto diário por clube — rotacionar clubes adversários
    # (alts) furava o cooldown de 1h do par e farmava troféu/XP a cada
    # poucos minutos. Troféu: no máximo 1 por clube a cada 24h; XP de
    # guerra: só na primeira guerra recompensada do clube em 24h.
    def _wars_rewarded_last_day(club_id, only_wins=False):
        # Beta 116 (S8): janela fechada — finished_at no futuro
        # (corrompido) contava para sempre e bloqueava troféu/XP do
        # clube; CAST casa a data gravada em BLOB.
        # Beta 289 (500#312): amistoso encerrado nao consome a janela
        # de recompensa da guerra valendo (ele nao paga nada).
        sql = ("SELECT COUNT(*) AS n FROM club_wars WHERE id != ? "
               "AND CAST(status AS TEXT) = 'finished' "
               "AND COALESCE(CAST(friendly AS INTEGER), 0) = 0 "
               f"AND CAST(finished_at AS TEXT) BETWEEN datetime('now', '-{CLUB_WAR_REWARD_WINDOW_DAYS} day') "
               f"AND datetime('now', '+{CLUB_WAR_REWARD_FUTURE_TOLERANCE_MINUTES} minutes') ")
        if only_wins:
            sql += "AND CAST(winner_club_id AS INTEGER) = ?"  # Beta 121: BLOB
            params = (war['id'], club_id)
        else:
            sql += "AND (CAST(club_a AS INTEGER) = ? OR CAST(club_b AS INTEGER) = ?)"
            params = (war['id'], club_id, club_id)
        return _safe_int(conn.execute(sql, params).fetchone()['n'])
    if winner_club_id and not _safe_int(war['friendly'], 0) \
            and _wars_rewarded_last_day(winner_club_id, only_wins=True) == 0:  # Beta 90: texto 'abc' truthy retinha o troféu
        conn.execute(
            "UPDATE clubs SET trophies = CASE WHEN COALESCE(CAST(trophies AS INTEGER), 0) >= 2147483647 THEN 2147483647 ELSE COALESCE(CAST(trophies AS INTEGER), 0) + 1 END WHERE id = ?",  # Ciclo 10: clamp int4
            (winner_club_id,))
    war_scores = {war_clubs[0]: score_a, war_clubs[1]: score_b}
    _friendly = bool(_safe_int(war['friendly'], 0))
    for club_id in war_clubs:  # Beta 121
        if not _friendly and _wars_rewarded_last_day(club_id) == 0:
            # Beta 143 (500#320): perdedor sem nenhum ponto nao ganha
            # XP de participacao — guerra combinada 0x2 (render duas
            # vezes) pagava 20 XP ao clube que so entregou. Vencedor
            # 50, empate 30, perdedor que pontuou 20, zerado 0.
            if club_id == winner_club_id:
                xp = CLUB_WAR_WINNER_XP
            elif not winner_club_id:
                xp = CLUB_WAR_DRAW_XP
            elif war_scores.get(club_id, 0.0) > 0:
                xp = CLUB_WAR_LOSER_XP
            else:
                xp = 0
            if xp:
                _club_xp(conn, club_id, xp)
        _club_event(conn, club_id, '', 'war_finished',
                    f"{score_a:g} x {score_b:g}")
    return True

def _club_war_candidates(conn, war, window_end):
    """Partidas encerradas entre os elencos dentro da janela da guerra.

    Beta 72: ponto só de quem ainda é membro atual do clube do elenco e
    não está banido dele (expulso/banido depois do aceite não pontua).
    Beta 120: consulta única usada na pré-checagem de leitura e no
    sync sob trava (as duas não podem divergir)."""
    return conn.execute("""
        SELECT g.id, g.white_user, g.black_user, g.winner, g.status, g.updated_at,
               -- Beta 289 (500#321): meios-lances contados no SQL pela
               -- chave "uci" de cada entrada, sem trazer nem parsear o
               -- historico JSON inteiro de cada candidata (pre-checagem
               -- e sync liam/parseavam tudo, 2x por abertura do clube).
               -- Historico real tem exatamente um "uci" por meio-lance;
               -- SAN nunca contem a sequencia com aspas. LENGTH/REPLACE
               -- existem iguais no SQLite e no Postgres.
               (CASE WHEN ((LENGTH(CAST(g.history AS TEXT)) - LENGTH(REPLACE(CAST(g.history AS TEXT), '"uci"', ''))) / 5) >= (CASE WHEN CAST(g.history AS TEXT) LIKE '["%' THEN ((LENGTH(CAST(g.history AS TEXT)) - LENGTH(REPLACE(CAST(g.history AS TEXT), '","', ''))) / 3) + ((LENGTH(CAST(g.history AS TEXT)) - LENGTH(REPLACE(CAST(g.history AS TEXT), '", "', ''))) / 4) + 1 ELSE 0 END) THEN ((LENGTH(CAST(g.history AS TEXT)) - LENGTH(REPLACE(CAST(g.history AS TEXT), '"uci"', ''))) / 5) ELSE (CASE WHEN CAST(g.history AS TEXT) LIKE '["%' THEN ((LENGTH(CAST(g.history AS TEXT)) - LENGTH(REPLACE(CAST(g.history AS TEXT), '","', ''))) / 3) + ((LENGTH(CAST(g.history AS TEXT)) - LENGTH(REPLACE(CAST(g.history AS TEXT), '", "', ''))) / 4) + 1 ELSE 0 END) END)
               AS history_plies,
               wa.club_id AS white_club, ba.club_id AS black_club
        FROM games g
        JOIN club_war_members wa ON CAST(wa.war_id AS INTEGER) = ? AND CAST(wa.username AS TEXT) = CAST(g.white_user AS TEXT)
        JOIN club_war_members ba ON CAST(ba.war_id AS INTEGER) = ? AND CAST(ba.username AS TEXT) = CAST(g.black_user AS TEXT)
        JOIN club_members cma ON CAST(cma.club_id AS INTEGER) = CAST(wa.club_id AS INTEGER) AND CAST(cma.username AS TEXT) = CAST(g.white_user AS TEXT)
        JOIN club_members cmb ON CAST(cmb.club_id AS INTEGER) = CAST(ba.club_id AS INTEGER) AND CAST(cmb.username AS TEXT) = CAST(g.black_user AS TEXT)
        WHERE CAST(g.game_type AS TEXT) = 'pvp' AND CAST(g.winner AS TEXT) IN ('white', 'black', 'draw')
          -- Beta 139 (500#314): so partida ENCERRADA pontua; ativa com
          -- winner gravado (corrompido/antecipado) entrava na guerra.
          AND CAST(g.status AS TEXT) IN ('checkmate','stalemate','insufficient_material','dead_position','seventy_five_moves','fivefold_repetition','threefold_repetition','fifty_moves','draw_agreed','draw','resigned','timeout','aborted','finished')
          AND CAST(wa.club_id AS INTEGER) != CAST(ba.club_id AS INTEGER)
          AND NOT EXISTS (SELECT 1 FROM club_bans bn
                          WHERE CAST(bn.club_id AS INTEGER) = CAST(wa.club_id AS INTEGER) AND CAST(bn.username AS TEXT) = CAST(g.white_user AS TEXT))
          AND NOT EXISTS (SELECT 1 FROM club_bans bn
                          WHERE CAST(bn.club_id AS INTEGER) = CAST(ba.club_id AS INTEGER) AND CAST(bn.username AS TEXT) = CAST(g.black_user AS TEXT))  -- Beta 101: CAST casa texto em BLOB (join/IN falhavam em silêncio)
          AND CAST(g.updated_at AS TEXT) >= CAST(? AS TEXT) AND CAST(g.updated_at AS TEXT) <= ?
          -- Beta 289 (500#321): ja pontuada nem volta como candidata
          -- (antes vinha, parseava o JSON e era descartada em Python).
          AND NOT EXISTS (SELECT 1 FROM club_war_games cwg
                          WHERE CAST(cwg.war_id AS INTEGER) = ?
                            AND CAST(cwg.game_id AS TEXT) = CAST(g.id AS TEXT))
        ORDER BY CAST(g.updated_at AS TEXT) ASC, g.id ASC
    """, (war['id'], war['id'], war['starts_at'],
          window_end.strftime('%Y-%m-%d %H:%M:%S'), war['id'])).fetchall()


def _club_war_has_unscored(conn, war, window_end) -> bool:
    """Beta 120: há candidato que o sync realmente pontuaria?

    Espelha as regras do sync (já contado, histórico >= 10, teto de
    10 por jogador simulado na mesma ordem) só com SELECT — é a
    pré-checagem que decide se o GET precisa da trava de escrita."""
    candidates = _club_war_candidates(conn, war, window_end)
    if not candidates:
        return False
    counted = {_as_text(r['game_id']) for r in conn.execute(
        "SELECT game_id FROM club_war_games WHERE CAST(war_id AS INTEGER) = ?", (_safe_int(war['id']),)).fetchall()}  # Beta 124: gemea BLOB reconhecida
    per_player = {}
    for r in conn.execute(
            "SELECT MAX(CAST(white_user AS TEXT)) AS white_user, MAX(CAST(black_user AS TEXT)) AS black_user "
            "FROM club_war_games WHERE CAST(war_id AS INTEGER) = ? GROUP BY CAST(game_id AS TEXT)",
            (_safe_int(war['id']),)).fetchall():  # Beta 124: teto por jogador sem gemea
        per_player[_as_text(r['white_user'])] = per_player.get(_as_text(r['white_user']), 0) + 1
        per_player[_as_text(r['black_user'])] = per_player.get(_as_text(r['black_user']), 0) + 1
    for game in candidates:
        if _as_text(game['id']) in counted:  # Beta 124
            continue
        # Beta 143 (500#315/#316): mesmo minimo por desfecho e mesmo
        # teto por jogador do sync — a pre-checagem nao pode divergir.
        if _safe_int(game['history_plies']) < _club_war_min_plies(game['status']):  # Beta 289 (500#321)
            continue
        if _club_war_countable_points(
                _as_text(game['white_user']), _as_text(game['black_user']),
                _safe_int(game['white_club']), _safe_int(game['black_club']),
                _as_text(game['winner']), per_player) is None:
            continue
        return True
    return False


def _club_sync_war(conn, war):
    """Conta partidas encerradas entre os elencos e encerra guerra vencida.

    O placar é materializado em club_war_games com chave (war_id, game_id):
    sincronizar duas vezes (dois membros abrindo o clube juntos) nunca conta
    a mesma partida de novo. Teto de 10 partidas pontuadas por jogador evita
    farmar a guerra sozinho contra um único adversário.

    Beta 120 (#83): pré-checagem somente-leitura antes da trava. GET do
    clube sincronizava as 12 guerras de qualquer status tomando BEGIN
    IMMEDIATE sempre — sem nada vencido, sob trava externa o GET
    esperava e virava 500. Agora: guerra encerrada nem olha; pendente
    só toma trava se expirou; ativa só se venceu, tem candidato não
    pontuado ou placar gravado divergente. Havendo transição, o sync
    completo roda sob a trava como antes (pagamento/placar frescos).
    Quem já está em transação de escrita (POSTs) segue direto.
    """
    import datetime
    status = _as_text(war['status'])  # Beta 102
    if status not in ('pending', 'active'):
        return
    if status == 'pending':
        created = _club_parse_text(war['created_at'])
        now_pending = _utcnow_naive()
        # Beta 108 (300#114): created_at corrompido (texto/BLOB) fazia o
        # parse voltar None e a pendente NUNCA expirava — os dois clubes
        # ficavam bloqueados para sempre (toda declaração nova levava
        # 409). Data ilegível ou no futuro além da tolerância de relógio
        # também expira: pendente legítima tem data legível e passada.
        if created is not None and \
                now_pending - created <= datetime.timedelta(hours=CLUB_WAR_PENDING_TTL_HOURS) and \
                created - now_pending <= datetime.timedelta(minutes=CLUB_WAR_PENDING_FUTURE_TOLERANCE_MINUTES):
            return  # pendente dentro do prazo: GET não escreve nada
        if not getattr(conn, 'in_transaction', False):
            conn.execute("BEGIN IMMEDIATE")
        # Beta 120: finished_at gravado na expiração (cooldown do par).
        conn.execute(
            "UPDATE club_wars SET status = 'expired', "
            "finished_at = CURRENT_TIMESTAMP "
            "WHERE id = ? AND CAST(status AS TEXT) = 'pending'",
            (war['id'],))
        return
    now = _utcnow_naive()
    ends = _club_parse_text(war['ends_at'])
    window_end = min(now, ends) if ends else now
    if not getattr(conn, 'in_transaction', False):
        # Pré-checagem de leitura: sem transição, nenhuma trava.
        score_a, score_b, _ = _club_war_scores(conn, war['id'])
        needs_sync = ends is None or now >= ends or \
            _finite_float(war['score_a']) != score_a or \
            _finite_float(war['score_b']) != score_b or \
            _club_war_has_unscored(conn, war, window_end)
        if not needs_sync:
            return
        # Beta 72: sincronizar sob BEGIN IMMEDIATE — sem a trava, dois
        # syncs simultâneos furavam o teto de 10 partidas por jogador.
        conn.execute("BEGIN IMMEDIATE")
        # Relê sob a trava: outro sync pode ter encerrado/pontuado no
        # meio do caminho; o corpo abaixo usa a linha fresca.
        fresh = conn.execute(
            f"SELECT {_CLUB_WAR_ROW_COLUMNS} FROM club_wars WHERE id = ?", (war['id'],)).fetchone()
        if not fresh or _as_text(fresh['status']) != 'active':
            return
        war = fresh
        now = _utcnow_naive()
        ends = _club_parse_text(war['ends_at'])
        window_end = min(now, ends) if ends else now
    candidates = _club_war_candidates(conn, war, window_end)
    counted = {_as_text(r['game_id']) for r in conn.execute(
        "SELECT game_id FROM club_war_games WHERE CAST(war_id AS INTEGER) = ?", (_safe_int(war['id']),)).fetchall()}  # Beta 124: gemea BLOB reconhecida
    per_player = {}
    for r in conn.execute(
            "SELECT MAX(CAST(white_user AS TEXT)) AS white_user, MAX(CAST(black_user AS TEXT)) AS black_user "
            "FROM club_war_games WHERE CAST(war_id AS INTEGER) = ? GROUP BY CAST(game_id AS TEXT)",
            (_safe_int(war['id']),)).fetchall():  # Beta 124: teto por jogador sem gemea
        per_player[_as_text(r['white_user'])] = per_player.get(_as_text(r['white_user']), 0) + 1  # Beta 101: chave decodificada
        per_player[_as_text(r['black_user'])] = per_player.get(_as_text(r['black_user']), 0) + 1
    for game in candidates:
        if _as_text(game['id']) in counted:  # Beta 124
            continue
        # Beta 72: partida pontuada exige histórico mínimo (rendição/
        # abandono instantâneo não conta). Beta 143 (500#316):
        # rendição/abandono exige 20 meios-lances, o dobro do mate/
        # empate — 10 meios-lances e render combinado era farm barato.
        if _safe_int(game['history_plies']) < _club_war_min_plies(game['status']):  # Beta 289 (500#321)
            continue
        # Beta 101: winner/clubes decodificados — BLOB contava empate como vitória do lado errado
        winner_text = _as_text(game['winner'])
        white_club, black_club = _safe_int(game['white_club']), _safe_int(game['black_club'])
        # Beta 143 (500#315): teto por jogador, nao por partida (ver
        # _club_war_countable_points). Sem ponto p/ ninguem, nao grava.
        countable = _club_war_countable_points(
            _as_text(game['white_user']), _as_text(game['black_user']),
            white_club, black_club, winner_text, per_player)
        if countable is None:
            continue
        points, counted_users = countable
        inserted = conn.execute(
            # Beta 124: INSERT OR IGNORE nao colidia com gemea BLOB.
            # Beta 139 (500#308): counted_at e quando a partida
            # TERMINOU (updated_at), nao quando o sync rodou — sync
            # tardio jogava os pontos p/ a temporada do mes errado.
            "INSERT INTO club_war_games "
            "(war_id, game_id, points_a, points_b, white_user, black_user, winner, counted_at) "
            "SELECT ?, ?, ?, ?, ?, ?, ?, ? WHERE NOT EXISTS (SELECT 1 FROM club_war_games "
            "WHERE CAST(war_id AS INTEGER) = ? AND CAST(game_id AS TEXT) = ?)",
            (war['id'], _as_text(game['id']), points.get(_safe_int(war['club_a']), 0.0),
             points.get(_safe_int(war['club_b']), 0.0), _as_text(game['white_user']),
             _as_text(game['black_user']), winner_text, _as_text(game['updated_at']),
             _safe_int(war['id']), _as_text(game['id'])))
        if inserted.rowcount == 1:
            # Beta 143 (500#315): so consome teto quem estava sob ele;
            # quem ja estava no teto nao acumula alem do limite.
            for counted_user in counted_users:
                per_player[counted_user] = per_player.get(counted_user, 0) + 1
    score_a, score_b, _ = _club_war_scores(conn, war['id'])
    conn.execute(
        "UPDATE club_wars SET score_a = ?, score_b = ? WHERE id = ? AND CAST(status AS TEXT) = 'active'",
        (score_a, score_b, war['id']))
    # Beta 108 (300#114): ends_at corrompido (parse None) também nunca
    # encerrava a guerra ativa e bloqueava os clubes para sempre.
    # Encerra agora com o placar contado (a regra de recompensa do
    # _club_finish_war continua valendo: sem 2 partidas, cancela).
    if ends is None or now >= ends:
        winner = war['club_a'] if score_a > score_b else war['club_b'] if score_b > score_a else None
        _club_finish_war(conn, war, winner)


def _club_finish_expired_tournaments(conn, club_id, now=None):
    """Beta 108 (300#112): torneio interno nunca virava 'finished' — o
    status ficava 'open' para sempre depois do ends_at (a tela mostrava
    torneio encerrado como aberto e nada distinguia ativo de velho).
    Encerra os vencidos (ends_at corrompido também encerra, como a
    guerra pendente da Beta 108) com UPDATE guardado pelo status, para
    dois detalhes simultâneos não disputarem a transição."""
    import datetime
    now = now or _utcnow_naive()
    # Beta 120 (#83): pré-checagem somente-leitura — sem torneio aberto
    # vencido, o GET não toma trava de escrita (antes o BEGIN IMMEDIATE
    # era incondicional). Havendo vencido, relê sob a trava.
    def _expired_open():
        return [row for row in conn.execute(
            "SELECT id, ends_at FROM club_tournaments WHERE club_id = ? "
            "AND CAST(status AS TEXT) = 'open'", (club_id,)).fetchall()
            if _club_parse_text(row['ends_at']) is None
            or _club_parse_text(row['ends_at']) <= now]
    expired = _expired_open()
    if not expired:
        return 0
    if not getattr(conn, 'in_transaction', False):
        conn.execute("BEGIN IMMEDIATE")  # mesmo padrão do _club_sync_war
        expired = _expired_open()
    finished = 0
    for row in expired:
        claimed = conn.execute(
            "UPDATE club_tournaments SET status = 'finished' WHERE id = ? "
            "AND CAST(status AS TEXT) = 'open'", (row['id'],))
        finished += claimed.rowcount
    return finished


def _club_war_payload(conn, war, club_id, include_messages=True, id_cache=None,
                      viewer=''):
    """Guerra do ponto de vista de um dos clubes (placar, MVP, elenco).

    Ciclo 16: mensagem de quem o viewer bloqueou some p/ ele no
    chat da guerra, igual ao chat do clube desde o ciclo 13 (so
    esse sentido; demais membros seguem vendo). viewer vazio =
    sem filtro (nenhum bloqueio casa com ''), payload de sempre.
    Moderacao da guerra (apagar/denunciar) segue decisao do
    Gabriel — isto e so o filtro de bloqueio."""
    # Beta 121: comparação normalizada — club_a em BLOB (b'2') != 2
    # invertia o ponto de vista (placar/adversário trocados).
    mine_is_a = _safe_int(war['club_a']) == club_id
    opponent_id = _safe_int(war['club_b']) if mine_is_a else _safe_int(war['club_a'])
    opponent = conn.execute(
        "SELECT id, name, badge_id, tag FROM clubs WHERE id = ?", (opponent_id,)).fetchone()
    score_a, score_b, games = _club_war_scores(conn, war['id'])
    # Pontos por jogador: vitória 1, empate 0,5 (MVP e tabela da guerra).
    player_points = {}
    for r in conn.execute(
            # Beta 125: gemea TEXT+BLOB da mesma partida dobrava MVP/stats
            # (o placar ja deduplicava desde a Beta 124).
            "SELECT MAX(CAST(white_user AS TEXT)) AS white_user, "
            "MAX(CAST(black_user AS TEXT)) AS black_user, "
            "MAX(CAST(winner AS TEXT)) AS winner FROM club_war_games "
            "WHERE CAST(war_id AS INTEGER) = ? GROUP BY CAST(game_id AS TEXT)",
            (_safe_int(war['id']),)).fetchall():
        # Beta 139 (500#317): winner fora do dominio nao vira vitoria
        # das pretas nem MVP arbitrario; linha podre e ignorada.
        if _as_text(r['winner']) not in ('white', 'black', 'draw'):
            continue
        # Beta 101: decodificado — empate em BLOB virava vitória das pretas no placar de pontos
        if _as_text(r['winner']) == 'draw':
            player_points[_as_text(r['white_user'])] = player_points.get(_as_text(r['white_user']), 0) + CLUB_WAR_DRAW_POINTS
            player_points[_as_text(r['black_user'])] = player_points.get(_as_text(r['black_user']), 0) + CLUB_WAR_DRAW_POINTS
        else:
            winner_user = _as_text(r['white_user']) if _as_text(r['winner']) == 'white' else _as_text(r['black_user'])
            player_points[winner_user] = player_points.get(winner_user, 0) + CLUB_WAR_WIN_POINTS
    roster = {_as_text(r['username']): r['club_id'] for r in conn.execute(
        "SELECT username, club_id FROM club_war_members WHERE war_id = ?", (war['id'],)).fetchall()}
    member_stats = sorted(
        ({'username': _as_text(u), 'club_id': roster.get(_as_text(u)), 'points': p}  # Beta 94: roster por nome decodificado
         # Beta 139 (500#317): quem nao esta no elenco nao entra no
         # MVP/stats (linha de guerra forjada/corrompida).
         for u, p in player_points.items()
         if not roster or _as_text(u) in roster),  # roster vazio = guerra legada
        key=lambda item: (-item['points'], item['username']))[:CLUB_WAR_MEMBER_STATS_LIMIT]
    mvp = member_stats[0]['username'] if member_stats else None
    # Beta 294: guerra com nome/capa atuais (stats, MVP, chat).
    _war_ids = player_identities(conn, [m['username'] for m in member_stats]
                                 + [_as_text(war['created_by'])], cache=id_cache)
    for _m in member_stats:
        _m['display_name'] = display_name_of(_war_ids, _m['username'])
        _m['active_banner'] = banner_of(_war_ids, _m['username'])
    # Beta 72: chat da guerra não vaza para não-membro do clube público.
    # Beta 294: consulta segue so para membro (como antes); o nome
    # atual entra na montagem abaixo.
    _war_msg_rows = conn.execute(
        "SELECT id, sender, club_id, content, created_at FROM club_war_messages "
        "WHERE war_id = ? AND COALESCE(CAST(moderation_state AS TEXT), '') = '' "
        # Ciclo 16: mesmo NOT EXISTS do chat do clube (ciclo 13).
        "AND NOT EXISTS (SELECT 1 FROM user_blocks ub "
        "WHERE CAST(ub.blocker AS TEXT) = CAST(? AS TEXT) "
        "AND CAST(ub.blocked AS TEXT) "
        "= CAST(club_war_messages.sender AS TEXT)) "
        f"ORDER BY id DESC LIMIT {CLUB_WAR_MESSAGES_LIMIT}",
        (war['id'], viewer)).fetchall() if include_messages else []
    _war_msg_ids = player_identities(conn, [r['sender'] for r in _war_msg_rows], cache=id_cache) if include_messages else {}
    messages = ([{
        'id': r['id'],
        'sender': _as_text(r['sender']),
        'sender_display_name': display_name_of(_war_msg_ids, r['sender']),  # Beta 294
        'sender_name_effect': name_effect_of(_war_msg_ids, r['sender']),  # Beta 358 juiz 2
        'club_id': r['club_id'], 'content': _as_text(r['content']),  # Beta 94
        'created_at': _as_text(r['created_at']),
    } for r in _war_msg_rows][::-1]
        if include_messages else [])
    head = conn.execute("""
        SELECT winner_club_id, COUNT(*) AS n FROM club_wars
        WHERE status = 'finished' AND ((CAST(club_a AS INTEGER) = ? AND CAST(club_b AS INTEGER) = ?) OR (CAST(club_a AS INTEGER) = ? AND CAST(club_b AS INTEGER) = ?))
        GROUP BY winner_club_id
    """, (club_id, opponent_id, opponent_id, club_id)).fetchall()
    head_to_head = {'wins': 0, 'losses': 0, 'draws': 0}
    for r in head:
        if r['winner_club_id'] is None:
            head_to_head['draws'] += r['n']
        elif _safe_int(r['winner_club_id']) == club_id:  # Beta 121: BLOB
            head_to_head['wins'] += r['n']
        elif _safe_int(r['winner_club_id']) == opponent_id:
            head_to_head['losses'] += r['n']
        # Beta 139 (500#317): winner_club_id de terceiro (corrompido)
        # nao conta como derrota de ninguem.
    return {
        'id': war['id'], 'status': _as_text(war['status']), 'friendly': bool(_safe_int(war['friendly'], 0)),  # Beta 90/94
        'duration_hours': _safe_int(war['duration_hours'], CLUB_WAR_DURATION_DEFAULT_HOURS), 'starts_at': _as_text(war['starts_at']),  # Beta 89/94
        'ends_at': _as_text(war['ends_at']), 'created_by': _as_text(war['created_by']),  # Beta 94
        'created_by_display_name': display_name_of(_war_ids, war['created_by']),  # Beta 294
        'opponent': {'id': opponent_id, 'name': _as_text(opponent['name']) if opponent else '?',  # Beta 94
                     'badge_id': _safe_int(opponent['badge_id'], 1) if opponent else 1,  # Beta 91
                     'tag': _as_text(opponent['tag']) if opponent else ''},  # Beta 94
        'score': score_a if mine_is_a else score_b,
        'opponent_score': score_b if mine_is_a else score_a,
        'games': games, 'mvp': mvp,
        'mvp_display_name': display_name_of(_war_ids, mvp) if mvp else None,  # Beta 294
        'member_stats': member_stats,
        # Beta 139 (500#317): vencedor so se for um dos dois clubes.
        'winner_club_id': (_safe_int(war['winner_club_id'])
                           if _safe_int(war['winner_club_id']) in
                           (_safe_int(war['club_a']), _safe_int(war['club_b']))
                           else None),
        'is_challenger': mine_is_a, 'messages': messages,
        'head_to_head': head_to_head,
    }


# Ciclo 3 (clubes Fase C): patch aditivo das acoes de clube. A tela
# nova aplica a resposta em activeClubPayload e re-renderiza local,
# sem recarregar o detalhe inteiro; a aba antiga ignora os campos
# novos e segue recarregando. Os dicts abaixo espelham o formato que
# o detalhe (clubs_detail/_club_extra_payload) ja manda, para o
# patch renderizar igual a recarga.
def _club_action_state(conn, club_id):
    """XP/nivel/trofeus/cofre/vagas atuais, p/ a tela nao ficar velha
    apos doar/check-in/meta/upgrade/guerra sem recarregar."""
    row = conn.execute(
        "SELECT xp, trophies, treasury, max_members FROM clubs "
        "WHERE id = ?", (club_id,)).fetchone()
    if not row:
        return {}
    xp = max(0, _safe_int(row['xp'], 0))
    return {
        'xp': xp,
        'level': _club_level(xp),
        'xp_next_level': _club_level(xp) * CLUB_XP_PER_LEVEL,
        'xp_in_level': xp % CLUB_XP_PER_LEVEL,
        'xp_for_next_level': CLUB_XP_PER_LEVEL,
        'level_bonus_slots': _club_level_bonus_slots(xp),
        'trophies': max(0, _safe_int(row['trophies'], 0)),
        'division': _club_division(row['trophies']),
        'treasury': max(0, _safe_int(row['treasury'])),
        'max_members': _club_effective_max_members(
            xp, row['max_members']),
        'base_max_members': max(
            CLUB_MIN_MAX_MEMBERS,
            min(CLUB_MAX_MEMBERS_SANE_CAP,
                _safe_int(row['max_members'], CLUB_DEFAULT_MAX_MEMBERS)
                or CLUB_DEFAULT_MAX_MEMBERS)),
    }


def _club_message_dict(conn, message_id):
    """Mensagem do chat no formato do detalhe (append local)."""
    row = conn.execute(
        "SELECT m.id, m.sender, m.content, m.sent_at, "
        "(SELECT COUNT(DISTINCT CAST(r.username AS TEXT)) "
        "FROM club_message_reactions r WHERE r.message_id = m.id) "
        "AS likes FROM club_messages m WHERE m.id = ?",
        (message_id,)).fetchone()
    if not row:
        return None
    ids = player_identities(conn, [row['sender']])
    return {'id': row['id'], 'sender': _as_text(row['sender']),
            'sender_display_name': display_name_of(ids, row['sender']),
            'sender_name_effect': name_effect_of(ids, row['sender']),
            'sender_banner': banner_of(ids, row['sender']),
            'content': _as_text(row['content']),
            'sent_at': _as_text(row['sent_at']),
            'likes': _safe_int(row['likes'])}


def _club_pinned_dict(conn, club_id, message_id):
    """Fixada no formato de extra.pinned_message (ou None)."""
    if not message_id:
        return None
    row = conn.execute(
        "SELECT id, sender, content, sent_at FROM club_messages "
        "WHERE id = ? AND club_id = ?", (message_id, club_id)).fetchone()
    if not row:
        return None
    ids = player_identities(conn, [row['sender']])
    return {'id': row['id'], 'sender': _as_text(row['sender']),
            'sender_display_name': display_name_of(ids, row['sender']),
            'sender_name_effect': name_effect_of(ids, row['sender']),
            'content': _as_text(row['content']),
            'sent_at': _as_text(row['sent_at'])}


def _club_poll_dict(conn, poll_id, username):
    """Enquete no formato de extra.polls (criar/votar/fechar)."""
    poll = conn.execute(
        f"SELECT {_CLUB_POLL_ROW_COLUMNS} FROM club_polls WHERE id = ?",
        (poll_id,)).fetchone()
    if not poll:
        return None
    options = [o for o in _safe_json_list(poll['options'])
               if isinstance(o, str)]
    votes = [0] * len(options)
    for vote in conn.execute(
            "SELECT option_index, "
            "COUNT(DISTINCT CAST(username AS TEXT)) AS n "
            "FROM club_poll_votes WHERE poll_id = ? "
            "GROUP BY option_index", (poll_id,)).fetchall():
        index = _safe_int(vote['option_index'], -1)
        if 0 <= index < len(votes):
            votes[index] += _safe_int(vote['n'], 0)
    my_vote = None
    if username:
        row = conn.execute(
            "SELECT option_index FROM club_poll_votes WHERE poll_id = ? "
            "AND CAST(username AS TEXT) = CAST(? AS TEXT)",
            (poll_id, username)).fetchone()
        if row:
            index = _safe_int(row['option_index'], -1)
            my_vote = index if 0 <= index < len(options) else None
    status = _as_text(poll['status'])
    if status == 'open' and _timestamp_expired(
            poll['created_at'], days=CLUB_POLL_MAX_AGE_DAYS):
        status = 'closed'
    ids = player_identities(conn, [poll['created_by']])
    return {'id': poll['id'], 'question': _as_text(poll['question']),
            'options': options, 'votes': votes, 'my_vote': my_vote,
            'status': status, 'created_by': _as_text(poll['created_by']),
            'created_by_display_name':
                display_name_of(ids, poll['created_by'])}


def _club_event_dict(conn, event_id, username):
    """Evento no formato de extra.events (criar/RSVP). going sai []
    como no detalhe enxuto; a tela le going_count/going_details."""
    event = conn.execute(
        f"SELECT {_CLUB_EVENT_ROW_COLUMNS} FROM club_calendar_events "
        "WHERE id = ?", (event_id,)).fetchone()
    if not event:
        return None
    names, seen = [], set()
    for row in conn.execute(
            "SELECT CAST(username AS TEXT) AS username "
            "FROM club_event_rsvps WHERE event_id = ? "
            "AND CAST(status AS TEXT) = 'going' ORDER BY username",
            (event_id,)).fetchall():
        name = _as_text(row['username'])
        if name not in seen:
            seen.add(name)
            names.append(name)
    shown = names[:CLUB_EVENT_GOING_PAYLOAD_LIMIT]
    ids = player_identities(conn, [event['created_by']] + shown)
    return {'id': event['id'], 'title': _as_text(event['title']),
            'starts_at': _as_text(event['starts_at']),
            'created_by': _as_text(event['created_by']),
            'created_by_display_name':
                display_name_of(ids, event['created_by']),
            'going': [],
            'going_details': [{'username': name,
                               'display_name': display_name_of(ids, name),
                               'active_banner': banner_of(ids, name)}
                              for name in shown],
            'going_count': len(names),
            'i_am_going': bool(username and username in names)}


def _club_tournament_dict(conn, tournament_id):
    """Torneio recem-criado no formato de extra.tournaments."""
    row = conn.execute(
        f"SELECT {_CLUB_TOURNAMENT_ROW_COLUMNS} FROM club_tournaments "
        "WHERE id = ?", (tournament_id,)).fetchone()
    if not row:
        return None
    return {'id': row['id'], 'name': _as_text(row['name']),
            'starts_at': _as_text(row['starts_at']),
            'ends_at': _as_text(row['ends_at']),
            'status': _as_text(row['status']), 'standings': []}


def _club_challenge_dict(conn, challenge_id, username):
    """Desafio recem-criado no formato de challenges do detalhe."""
    row = conn.execute(
        "SELECT id, creator, time_control, mode, status, game_id, "
        "created_at FROM club_challenges WHERE id = ?",
        (challenge_id,)).fetchone()
    if not row:
        return None
    ids = player_identities(conn, [row['creator']])
    return {'id': row['id'], 'creator': _as_text(row['creator']),
            'creator_display_name': display_name_of(ids, row['creator']),
            'creator_banner': banner_of(ids, row['creator']),
            'time_control': _as_text(row['time_control']),
            'mode': _as_text(row['mode']),
            'status': _as_text(row['status']),
            'game_id': (_as_text(row['game_id'])
                        if _as_text(row['creator']) == username else None),
            'created_at': _as_text(row['created_at'])}


def _club_member_patch(conn, club_id, username):
    """Membro aprovado: linha da lista + stats, nos formatos do
    detalhe, p/ entrar na pagina local sem recarregar."""
    row = conn.execute(f"""
        SELECT cm.username, cm.role, cm.nickname, cm.title,
               COALESCE(cm.checkins, 0) AS checkins,
               COALESCE(cm.donated, 0) AS donated, cm.joined_at,
               COALESCE(u.rating, {CLUB_RATING_FALLBACK}) AS rating,
               u.avatar, u.active_frame, u.display_name, u.active_banner
        FROM club_members cm
        JOIN users u ON CAST(cm.username AS TEXT) = CAST(u.username AS TEXT)
        WHERE cm.club_id = ?
          AND CAST(cm.username AS TEXT) = CAST(? AS TEXT)
    """, (club_id, username)).fetchone()
    if not row:
        return {}
    name = _as_text(row['username'])
    member = {
        'username': name, 'role': _as_text(row['role']),
        'rating': _safe_int(row['rating'], CLUB_RATING_FALLBACK),
        'display_name': _as_text(row['display_name']) or name,
        'active_banner': _as_text(row['active_banner']),
        'nickname': _as_text(row['nickname']),
        'title': _as_text(row['title']),
        **_avatar_fields(row['avatar'], None, name),
        'active_frame': _as_text(row['active_frame']),
    }
    stats = _club_member_stats(conn, [name])[name]
    checkins = _safe_int(row['checkins'])
    donated = _safe_int(row['donated'])
    member_stats = {
        'username': name, 'role': member['role'],
        'rating': member['rating'],
        'display_name': member['display_name'],
        'active_banner': member['active_banner'],
        'nickname': member['nickname'], 'title': member['title'],
        'joined_at': _as_text(row['joined_at']),
        'checkins': checkins, 'donated': donated, 'online': False,
        'contribution': round(
            checkins + donated / CLUB_CONTRIBUTION_DONATED_COINS_PER_POINT,
            1),
        **stats,
    }
    return {'member': member, 'member_stats': member_stats}


def _club_war_action_patch(conn, club_id, war_id, viewer=''):
    """Guerra afetada: current_war completa se pendente/ativa, ou a
    entrada leve de historico (mesmo formato do detalhe enxuto) se
    encerrou/recusou/cancelou; + estado (trofeus/XP) do clube."""
    war = conn.execute(
        f"SELECT {_CLUB_WAR_ROW_COLUMNS} FROM club_wars WHERE id = ?",
        (war_id,)).fetchone()
    state = _club_action_state(conn, club_id)
    if not war:
        return {'current_war': None, 'war_history_entry': None, **state}
    payload = _club_war_payload(conn, war, club_id, include_messages=True,
                                viewer=viewer)  # Ciclo 16: bloqueio
    if payload['status'] in ('pending', 'active'):
        return {'current_war': payload, 'war_history_entry': None,
                **state}
    entry = {**payload, 'messages': [], 'member_stats': [],
             'mvp': None, 'mvp_display_name': None,
             'head_to_head': {'wins': 0, 'losses': 0, 'draws': 0}}
    return {'current_war': None, 'war_history_entry': entry, **state}


def _club_member_stats(conn, usernames, club_id=None):
    """V/E/D, partidas da semana e Estudos de cada membro em poucas consultas.

    Ciclo 12: clube grande (acima do limiar, com club_id) troca o
    IN (2N binds — clube de ~16 mil membros estourava o teto de
    parametros do Postgres) por JOIN club_members+users, mesmo
    universo de sempre (membro sem conta fica fora pelo JOIN users
    e resultado fora de `usernames` e descartado no Python, como
    antes); gemea TEXT+BLOB nao dobra pelo DISTINCT por partida.
    Janela pequena (pagina de membros) segue no IN."""
    stats = {u: {'games': 0, 'wins': 0, 'draws': 0, 'losses': 0,
                 'week_games': 0, 'studies': 0} for u in usernames}
    if not usernames:
        return stats
    _join = (club_id is not None
             and len(usernames) > CLUB_MEMBER_IN_SUBQUERY_THRESHOLD)
    marks = sql_placeholders(len(usernames))
    # Beta 72: agregação em SQL (GROUP BY) em vez de fetchall de todas as
    # partidas dos membros; week_games conta só PvP da semana-calendário
    # corrente, a mesma regra do resgate da meta.
    # Beta 141 (500#304): games/wins/draws/losses do clube (hall e
    # ranking internos) contam só PvP, nos dois lados — vitória contra
    # bot não infla o hall. O perfil público tem contagem própria e
    # fica fora do escopo deste item (não mexer aqui).
    week_start, week_end = _club_week_bounds()

    def _side(side, win_side):
        if _join:
            source = (
                "FROM games "
                "JOIN club_members cm ON cm.club_id = ? "
                f"AND CAST(cm.username AS TEXT) "
                f"= CAST(games.{side}_user AS TEXT) "
                "JOIN users u ON CAST(u.username AS TEXT) "
                "= CAST(cm.username AS TEXT) ")
            member_filter = ""
            params = (club_id,)
        else:
            source = "FROM games "
            member_filter = (
                f"AND CAST(games.{side}_user AS TEXT) IN ({marks})")
            params = tuple(usernames)
        sql = f"""
            SELECT DISTINCT CAST(games.id AS TEXT) AS gid,
                   CAST(games.{side}_user AS TEXT) AS username,
                   CAST(games.game_type AS TEXT) AS game_type,
                   CAST(games.updated_at AS TEXT) AS updated_at,
                   CASE WHEN CAST(games.winner AS TEXT) = 'draw'
                        THEN 'draw'
                        WHEN CAST(games.winner AS TEXT) = '{win_side}'
                        THEN 'win' ELSE 'loss' END AS result
            {source}WHERE CAST(games.winner AS TEXT)
                IN ('white', 'black', 'draw')
              AND CAST(games.game_type AS TEXT) = 'pvp'
              {member_filter}"""
        return sql, params

    _white_sql, _white_params = _side('white', 'white')
    _black_sql, _black_params = _side('black', 'black')
    rows = conn.execute(f"""
        SELECT username, COUNT(*) AS games,
               SUM(CASE WHEN result = 'win' THEN 1 ELSE 0 END) AS wins,
               SUM(CASE WHEN result = 'draw' THEN 1 ELSE 0 END) AS draws,
               SUM(CASE WHEN result = 'loss' THEN 1 ELSE 0 END) AS losses,
               SUM(CASE WHEN game_type = 'pvp' AND updated_at >= ?
                         AND updated_at < ? THEN 1 ELSE 0 END) AS week_games
        FROM ({_white_sql}
            UNION ALL
            {_black_sql}
        ) AS sides
        GROUP BY username
    """, (week_start, week_end,
          *_white_params, *_black_params)).fetchall()
    for r in rows:
        if r['username'] in stats:
            for key in ('games', 'wins', 'draws', 'losses', 'week_games'):
                stats[r['username']][key] = int(r[key] or 0)
    # Beta 141 (500#304): Estudos do clube só dos temas da whitelist
    # (a mesma de user.py sync_study_progress) — study_fast e
    # gambit_* são contadores próprios e não inflam o ranking de
    # Estudos; tema corrompido/NULL também fica fora. CAST casa
    # theme gravado em BLOB.
    _study_themes = ('attack', 'defense', 'mate1', 'mate2', 'mate3',
                     'pawn', 'knight', 'bishop', 'queen', 'king')
    _theme_marks = sql_placeholders(len(_study_themes))
    if _join:
        _study_sql = (
            "SELECT CAST(study_solved.username AS TEXT) AS username, "
            "COUNT(DISTINCT CAST(puzzle_id AS TEXT)) AS n "
            "FROM study_solved "
            "JOIN club_members cm ON cm.club_id = ? "
            "AND CAST(cm.username AS TEXT) "
            "= CAST(study_solved.username AS TEXT) "
            "JOIN users u ON CAST(u.username AS TEXT) "
            "= CAST(cm.username AS TEXT) "
            f"WHERE CAST(theme AS TEXT) IN ({_theme_marks}) "
            "GROUP BY CAST(study_solved.username AS TEXT)")
        _study_params = (club_id, *_study_themes)
    else:
        _study_sql = (
            "SELECT CAST(username AS TEXT) AS username, "
            "COUNT(DISTINCT CAST(puzzle_id AS TEXT)) AS n "
            f"FROM study_solved WHERE CAST(username AS TEXT) "
            f"IN ({marks}) AND CAST(theme AS TEXT) "
            f"IN ({_theme_marks}) "
            "GROUP BY CAST(username AS TEXT)")
        _study_params = (*usernames, *_study_themes)
    for r in conn.execute(_study_sql, _study_params).fetchall():
        if r['username'] in stats:
            stats[r['username']]['studies'] = int(r['n'] or 0)
    return stats

def _club_member_contribution(conn, club_id, username):
    """Ciclo 4: (contribution, checkins, donated) do membro numa
    consulta so, mesma formula do detalhe (war_points + checkins
    + donated/100, 1 casa; gemea mescla por MAX, como o extra).
    Campo aditivo de doar/check-in p/ o patch local acertar o top
    contribuidores mesmo fora da janela de 50, sem GET novo."""
    row = conn.execute(
        "SELECT "
        "(SELECT COALESCE(MAX(CAST(checkins AS INTEGER)), 0) "
        "FROM club_members WHERE club_id = ? "
        "AND CAST(username AS TEXT) = CAST(? AS TEXT)) AS checkins, "
        "(SELECT COALESCE(MAX(CAST(donated AS INTEGER)), 0) "
        "FROM club_members WHERE club_id = ? "
        "AND CAST(username AS TEXT) = CAST(? AS TEXT)) AS donated, "
        "COALESCE((SELECT SUM(points) FROM ("
        "SELECT DISTINCT CAST(wg.war_id AS INTEGER) AS wid, "
        "CAST(wg.game_id AS TEXT) AS gid, "
        "CASE WHEN CAST(wg.winner AS TEXT) = 'draw' THEN "
        f"{CLUB_WAR_DRAW_POINTS} "
        "WHEN CAST(wg.winner AS TEXT) = 'white' THEN "
        f"{CLUB_WAR_WIN_POINTS} ELSE 0 END AS points "
        "FROM club_war_games wg "
        "JOIN club_war_members wm "
        "ON CAST(wm.war_id AS INTEGER) = CAST(wg.war_id AS INTEGER) "
        "AND CAST(wm.club_id AS INTEGER) = ? "
        "AND CAST(wm.username AS TEXT) = CAST(wg.white_user AS TEXT) "
        "WHERE CAST(wg.white_user AS TEXT) = CAST(? AS TEXT) "
        "UNION ALL "
        "SELECT DISTINCT CAST(wg.war_id AS INTEGER), "
        "CAST(wg.game_id AS TEXT), "
        "CASE WHEN CAST(wg.winner AS TEXT) = 'draw' THEN "
        f"{CLUB_WAR_DRAW_POINTS} "
        "WHEN CAST(wg.winner AS TEXT) = 'black' THEN "
        f"{CLUB_WAR_WIN_POINTS} ELSE 0 END "
        "FROM club_war_games wg "
        "JOIN club_war_members wm "
        "ON CAST(wm.war_id AS INTEGER) = CAST(wg.war_id AS INTEGER) "
        "AND CAST(wm.club_id AS INTEGER) = ? "
        "AND CAST(wm.username AS TEXT) = CAST(wg.black_user AS TEXT) "
        "WHERE CAST(wg.black_user AS TEXT) = CAST(? AS TEXT)"
        ") AS war_sides), 0) AS war_points",
        (club_id, username, club_id, username,
         club_id, username, club_id, username)).fetchone()
    checkins = _safe_int(row['checkins']) if row else 0
    donated = _safe_int(row['donated']) if row else 0
    war_points = _finite_float(row['war_points']) if row else 0.0
    contribution = round(
        war_points + checkins
        + donated / CLUB_CONTRIBUTION_DONATED_COINS_PER_POINT, 1)
    return contribution, checkins, donated


def _records_from_rows(rows, is_member=True):
    """Ciclo 5: records do detalhe a partir de linhas ja ordenadas
    (cargo desc, rating desc, username asc) — fonte unica do detalhe
    e do patch de kick/join, p/ os dois nunca divergirem no empate
    (max() fica com o primeiro da ordem). Nao-membro: nomes None,
    media/best como sempre (Beta 138)."""
    ratings = [m['rating'] for m in rows] or [0]
    _games = max(rows, key=lambda m: m['games']) if rows else None
    _checkins = max(rows, key=lambda m: m['checkins']) if rows else None
    _donor = max(rows, key=lambda m: m['donated']) if rows else None
    return {
        'best_rating': max(ratings),
        'average_rating': round(sum(ratings) / len(ratings)),
        'most_games': _games['username'] if _games and is_member else None,
        'most_games_display_name': (
            _games['display_name'] if _games and is_member else None),
        'most_checkins': (
            _checkins['username'] if _checkins and is_member else None),
        'most_checkins_display_name': (
            _checkins['display_name'] if _checkins and is_member else None),
        'top_donor': _donor['username'] if _donor and is_member else None,
        'top_donor_display_name': (
            _donor['display_name'] if _donor and is_member else None),
    }


def _merge_club_record_rows(rows):
    """Mescla gemea TEXT+BLOB igual ao _club_extra_payload (maior
    cargo fica, checkins/donated por MAX) e ordena como o detalhe."""
    _merged = {}
    for r in rows:
        _name = _as_text(r['username'])
        _row = dict(r)
        if _name not in _merged:
            _merged[_name] = _row
        else:
            _keep = _merged[_name]
            if (CLUB_ROLE_RANK.get(_as_text(_row['role']), 0)
                    > CLUB_ROLE_RANK.get(_as_text(_keep['role']), 0)):
                _row['checkins'] = max(_safe_int(_row['checkins']),
                                       _safe_int(_keep['checkins']))
                _row['donated'] = max(_safe_int(_row['donated']),
                                      _safe_int(_keep['donated']))
                _merged[_name] = _row
            else:
                _keep['checkins'] = max(_safe_int(_keep['checkins']),
                                        _safe_int(_row['checkins']))
                _keep['donated'] = max(_safe_int(_keep['donated']),
                                       _safe_int(_row['donated']))
    merged = [{
        'username': _as_text(r['username']),
        'role': _as_text(r['role']),
        'rating': _safe_int(r['rating'], CLUB_RATING_FALLBACK),
        'display_name': _as_text(r['display_name'])
        or _as_text(r['username']),
        'checkins': _safe_int(r['checkins']),
        'donated': _safe_int(r['donated']),
        'games': 0,
    } for r in _merged.values()]
    merged.sort(key=lambda m: (-CLUB_ROLE_RANK.get(m['role'], 0),
                               -m['rating'], m['username']))
    return merged


def _club_record_holder(conn, club_id, column):
    """Ciclo 5: (username, display_name) do detentor de
    donated/checkins p/ o patch parcial de doar/check-in, em 1 SQL:
    o banco so devolve as linhas dos empatados no topo (metrica
    mesclada por MAX, gigante corrompido saneado como o _safe_int) e
    o desempate final (cargo, rating, username) roda em Python com a
    mesma mescla/saneamento do detalhe. column e lista fechada."""
    assert column in ('donated', 'checkins')
    _metric = (f"CASE WHEN CAST(cm.{column} AS INTEGER) "
               f"> 1000000000000000 "
               f"OR CAST(cm.{column} AS INTEGER) "
               f"< -1000000000000000 THEN 0 "
               f"ELSE COALESCE(CAST(cm.{column} AS INTEGER), 0) END")
    rows = conn.execute(f"""
        WITH grouped AS (
            SELECT CAST(cm.username AS TEXT) AS username,
                   MAX({_metric}) AS metric
            FROM club_members cm
            JOIN users u
              ON CAST(u.username AS TEXT) = CAST(cm.username AS TEXT)
            WHERE cm.club_id = ?
            GROUP BY CAST(cm.username AS TEXT))
        SELECT cm.username, cm.role,
               COALESCE(cm.checkins, 0) AS checkins,
               COALESCE(cm.donated, 0) AS donated,
               COALESCE(u.rating, {CLUB_RATING_FALLBACK}) AS rating,
               u.display_name
        FROM club_members cm
        JOIN users u
          ON CAST(u.username AS TEXT) = CAST(cm.username AS TEXT)
        WHERE cm.club_id = ?
          AND CAST(cm.username AS TEXT) IN (
              SELECT username FROM grouped
              WHERE metric = (SELECT MAX(metric) FROM grouped))
    """, (club_id, club_id)).fetchall()
    merged = _merge_club_record_rows(rows)
    if not merged:
        return None, None
    holder = max(merged, key=lambda m: m[column])
    return holder['username'], holder['display_name']


def _club_records(conn, club_id):
    """Ciclo 5: records completo p/ o patch de kick/aprovar pedido
    (qualquer campo pode mudar): 1 SQL membros + _club_member_stats
    (2 SQL, games) e a mesma conta do detalhe (_records_from_rows
    sobre linhas mescladas/ordenadas igual ao extra)."""
    rows = conn.execute(f"""
        SELECT cm.username, cm.role,
               COALESCE(cm.checkins, 0) AS checkins,
               COALESCE(cm.donated, 0) AS donated,
               COALESCE(u.rating, {CLUB_RATING_FALLBACK}) AS rating,
               u.display_name
        FROM club_members cm
        JOIN users u
          ON CAST(u.username AS TEXT) = CAST(cm.username AS TEXT)
        WHERE cm.club_id = ?
    """, (club_id,)).fetchall()
    merged = _merge_club_record_rows(rows)
    stats = _club_member_stats(
        conn, [m['username'] for m in merged], club_id=club_id)
    for m in merged:
        m['games'] = stats[m['username']]['games']
    return _records_from_rows(merged, is_member=True)


# Ciclo 13 (payload): particao do extra slim p/ defer/section.
# core = visivel ao abrir (cabecalho/escalares baratos, stats da
# janela, guerra); utilities = painel "Mais do clube" recolhido
# (stats de todos, war_points, atividade, enquetes/eventos/
# torneios/feed/rankings/records/missoes/relatorio); management
# = painel "Gerenciar clube" (codigo, notas, watchlist, banidos).
# Uniao = chaves do slim, sem sobreposicao: nucleo+utilidades+
# gestao mesclados == slim sem defer, chave a chave.
_CLUB_EXTRA_CORE_KEYS = (
    'my_role', 'level', 'xp', 'trophies', 'division',
    'announcement', 'pinned_message', 'welcome_message', 'rules',
    'slogan', 'tag', 'accent', 'treasury', 'max_members',
    'recruiting_open', 'weekly_goal', 'goal_claimed', 'founder',
    'founder_display_name', 'founder_banner', 'featured_member',
    'featured_display_name', 'featured_banner', 'age_days',
    'members_stats', 'current_war', 'war_history', 'followers',
    'is_following')
_CLUB_EXTRA_UTILITIES_KEYS = (
    'season_points', 'internal_ranking', 'top_contributors',
    'study_ranking', 'hall_of_fame', 'records', 'online_count',
    'activity', 'streak_days', 'missions', 'achievements',
    'polls', 'events', 'tournaments', 'feed', 'live_games',
    'recent_games', 'weekly_report')
_CLUB_EXTRA_MANAGEMENT_KEYS = (
    'invite_code', 'invite_code_expires_at',
    'invite_code_uses_remaining', 'officer_notes', 'watchlist',
    'bans')


def _club_extra_payload(conn, club, username, role,
                        members_window=None, slim=False, id_cache=None,
                        parts=None):
    """Utilidades do clube calculadas na leitura (sem tabelas de cache).

    Ciclo 3 (clubes Fase A/B): slim=True (tela pediu members_limit)
    corta bytes/SQL sem mudar o que a tela mostra — members_stats
    so dos membros da janela exibida (members_window, na ordem da
    pagina), nao-membro com members_stats=[], duplicacoes fora
    (events.going, feed>10, rankings internos projetados) e
    historico de guerra leve. slim=False = payload de sempre.
    Ciclo 13: parts=None = tudo (de sempre); parts={'core',...}
    calcula/devolve so as partes pedidas (defer/section, slim).
    Bloco adiado nao e calculado: sem utilities nao ha stats/
    war_points de todos, atividade, recentes, torneios, enquetes,
    eventos, feed nem temporada; members_stats do nucleo vem da
    janela (_club_members_stats_page, mesmos valores do slim).
    O sync de guerra roda sempre (gatilho de pagamento)."""
    import datetime
    club_id = club['id']
    _want_core = parts is None or 'core' in parts
    _want_util = parts is None or 'utilities' in parts
    _want_mgmt = parts is None or 'management' in parts
    # Beta 116 (#83/S4): sincroniza as guerras ANTES de montar o
    # payload e relê o clube. Antes o sync rodava no meio (depois das
    # conquistas) e trophies/xp/divisão saíam da linha velha lida no
    # detalhe — troféu pago na sincronização só aparecia na próxima
    # abertura. A escrita continua no GET de propósito: é o gatilho
    # que encerra guerra vencida e paga troféu/XP (os outros caminhos
    # — declarar/responder/cancelar/render — só sincronizam quando
    # alguém age sobre a guerra; tirar daqui atrasaria o pagamento
    # por tempo indeterminado).
    # Beta 120 (#83): sincroniza só pendente/ativa (encerrada não tem
    # transição) e o _club_sync_war só toma trava se houver transição
    # — GET sem nada vencido é somente-leitura.
    # Beta 139 (500#307): sync de TODAS as pendentes/ativas (antes
    # LIMIT 12 DESC: a 13a guerra vencida nunca expirava/encerrava
    # pelo detalhe). O payload segue mostrando as 12 recentes.
    for _war in conn.execute(
            f"SELECT {_CLUB_WAR_ROW_COLUMNS} FROM club_wars WHERE (CAST(club_a AS INTEGER) = ? OR CAST(club_b AS INTEGER) = ?) "
            "AND CAST(status AS TEXT) IN ('pending', 'active') "
            "ORDER BY id ASC",
            (club_id, club_id)).fetchall():
        _club_sync_war(conn, _war)
    _fresh_club = conn.execute(
        f"SELECT {_CLUB_ROW_COLUMNS} FROM clubs WHERE id = ?", (club_id,)).fetchone()
    if _fresh_club:
        club = _fresh_club
    # Beta 72: não-membro de clube público não vê interno (presença,
    # doações, check-ins, cofre, feed, chat da guerra, ids de partidas).
    is_member = role is not None
    members = conn.execute(f"""
        SELECT cm.username, cm.role, cm.nickname, cm.title,
               COALESCE(cm.checkins, 0) AS checkins,
               COALESCE(cm.donated, 0) AS donated,
               cm.joined_at, COALESCE(u.rating, {CLUB_RATING_FALLBACK}) AS rating,
               u.display_name, u.active_banner, u.active_frame,
               u.active_name_effect,
               u.presence_invisible AS presence_invisible,
               (SELECT p.last_seen_at FROM user_presence p
                WHERE CAST(p.username AS TEXT) = CAST(cm.username AS TEXT)
                ORDER BY (CAST(p.last_seen_at AS TEXT) IS NULL) ASC, CAST(p.last_seen_at AS TEXT) DESC LIMIT 1) AS last_seen_at  -- Beta 124: gemea nao duplica; tipo original (BLOB segue offline)
        FROM club_members cm JOIN users u ON CAST(u.username AS TEXT) = CAST(cm.username AS TEXT)
        WHERE cm.club_id = ?
          AND NOT (COALESCE(CAST(u.age_band AS TEXT),'') = 'under_13'
                   OR COALESCE(CAST(u.account_kind AS TEXT),'')
                      = 'child')
    """, (club_id,)).fetchall() if _want_util else []
    # Beta 124: gemea TEXT+BLOB em club_members duplicava o membro e
    # dobrava checkins/doacoes; mescla por username decodificado
    # (maior cargo, MAX de checkins/donated — nao soma a gemea).
    _merged = {}
    for r in members:
        _name = _as_text(r['username'])
        _row = dict(r)
        if _name not in _merged:
            _merged[_name] = _row
        else:
            _keep = _merged[_name]
            if CLUB_ROLE_RANK.get(_as_text(_row['role']), 0) > CLUB_ROLE_RANK.get(_as_text(_keep['role']), 0):
                _row['checkins'] = max(_safe_int(_row['checkins']), _safe_int(_keep['checkins']))
                _row['donated'] = max(_safe_int(_row['donated']), _safe_int(_keep['donated']))
                _merged[_name] = _row
            else:
                _keep['checkins'] = max(_safe_int(_keep['checkins']), _safe_int(_row['checkins']))
                _keep['donated'] = max(_safe_int(_keep['donated']), _safe_int(_row['donated']))
    members = list(_merged.values())
    usernames = [_as_text(r['username']) for r in members]
    # Ciclo 4: semente do cache com TODOS os membros (nome/capa/
    # moldura ja vieram no JOIN acima; mesmo fallback de
    # core/identity). Membro sem linha em users nao entra no JOIN,
    # logo nao e semeado e cai na busca/fallback de sempre.
    if id_cache is not None:
        for _r in members:
            _name = _as_text(_r['username'])
            id_cache.setdefault(_name, {
                'display_name': _as_text(_r['display_name']) or _name,
                'active_banner': _as_text(_r['active_banner']),
                'active_frame': _as_text(_r['active_frame']),
                'active_name_effect': (
                    _as_text(_r['active_name_effect'])
                    if _as_text(_r['active_name_effect'])
                    in NAME_EFFECT_ITEMS else '')})
    # Ciclo 3 (Fase B5): nao-membro recebe tudo zerado — nao calcula
    # stats internas p/ descartar na saida (payload identico).
    stats = _club_member_stats(
        conn, usernames, club_id=club_id) if is_member and _want_util else {
        u: {'games': 0, 'wins': 0, 'draws': 0, 'losses': 0,
            'week_games': 0, 'studies': 0} for u in usernames}
    # Beta 72: pontos de guerra agregados em SQL, sem fetchall do histórico.
    war_points = {}
    # Ciclo 13 (payload): visitante nao paga war_points de todos
    # p/ receber contribuicao zerada (payload identico); idem
    # nucleo sem utilities.
    for r in (conn.execute(f"""
            -- Beta 125: DISTINCT por (guerra, partida, jogador): gemea
            -- TEXT+BLOB nao dobra a contribuicao do membro.
            SELECT username, SUM(points) AS pts FROM (
                SELECT DISTINCT CAST(wg.war_id AS INTEGER) AS wid,
                       CAST(wg.game_id AS TEXT) AS gid,
                       CAST(wg.white_user AS TEXT) AS username,
                       CASE WHEN CAST(wg.winner AS TEXT) = 'draw' THEN {CLUB_WAR_DRAW_POINTS}
                            WHEN CAST(wg.winner AS TEXT) = 'white' THEN {CLUB_WAR_WIN_POINTS} ELSE 0 END AS points
                FROM club_war_games wg
                JOIN club_war_members wm ON CAST(wm.war_id AS INTEGER) = CAST(wg.war_id AS INTEGER)
                     AND CAST(wm.club_id AS INTEGER) = ?
                     AND CAST(wm.username AS TEXT) = CAST(wg.white_user AS TEXT)
                UNION ALL
                SELECT DISTINCT CAST(wg.war_id AS INTEGER) AS wid,
                       CAST(wg.game_id AS TEXT) AS gid,
                       CAST(wg.black_user AS TEXT) AS username,
                       CASE WHEN CAST(wg.winner AS TEXT) = 'draw' THEN {CLUB_WAR_DRAW_POINTS}
                            WHEN CAST(wg.winner AS TEXT) = 'black' THEN {CLUB_WAR_WIN_POINTS} ELSE 0 END AS points
                FROM club_war_games wg
                JOIN club_war_members wm ON CAST(wm.war_id AS INTEGER) = CAST(wg.war_id AS INTEGER)
                     AND CAST(wm.club_id AS INTEGER) = ?
                     AND CAST(wm.username AS TEXT) = CAST(wg.black_user AS TEXT)
            ) AS war_sides GROUP BY username
            """, (club_id, club_id)).fetchall()
            if is_member and _want_util else []):
        if _as_text(r['username']) in usernames:
            war_points[_as_text(r['username'])] = _finite_float(r['pts'])  # Beta 86: pontos finitos
    now = _utcnow_naive()
    online_cutoff = (now - datetime.timedelta(seconds=PRESENCE_ONLINE_WINDOW_SECONDS)).strftime('%Y-%m-%d %H:%M:%S')
    online_ceiling = (now + datetime.timedelta(seconds=PRESENCE_FUTURE_TOLERANCE_SECONDS)).strftime('%Y-%m-%d %H:%M:%S')  # Beta 99: futuro não é online
    member_rows = []
    # Beta 106 (300#82): o total de check-ins é do CLUBE, não do visitante —
    # somar a partir das linhas zeradas de não-membro zerava o
    # weekly_report e o progresso da missão de check-ins. Os valores por
    # membro seguem zerados para visitante (Beta 72: interno); só o total
    # acumula o valor real do banco.
    checkins_total = 0
    for r in members:
        st = stats[_as_text(r['username'])]  # Beta 124
        real_checkins = _safe_int(r['checkins'])
        checkins_total += real_checkins
        checkins = real_checkins if is_member else 0
        donated = _safe_int(r['donated']) if is_member else 0
        member_rows.append({
            'username': _as_text(r['username']), 'role': _as_text(r['role']), 'rating': _safe_int(r['rating'], CLUB_RATING_FALLBACK),  # Beta 94
            # Beta 294: nome atual + capa (rankings internos do clube
            # herdam daqui: interno/contribuidores/estudos/hall).
            'display_name': _as_text(r['display_name']) or _as_text(r['username']),
            'active_banner': _as_text(r['active_banner']),
            'active_frame': _as_text(r['active_frame']),
            'active_name_effect': _as_text(r['active_name_effect'])
            if _as_text(r['active_name_effect'])
            in NAME_EFFECT_ITEMS else '',  # Beta 358
            'nickname': _as_text(r['nickname']), 'title': _as_text(r['title']),  # Beta 94
            'joined_at': _as_text(r['joined_at']), 'checkins': checkins, 'donated': donated,  # Beta 94
            # Beta 141 (500#263, parcial): o payload do clube não manda
            # mais o last_seen_at exato de ninguém (nem para membro) —
            # presença é só o bool online; a tela já guarda a ausência
            # da chave. O valor cru segue só nesta leitura interna.
            # Beta 149 (500#263): invisivel aparece offline tambem no clube.
            'online': bool(isinstance(r['last_seen_at'], str) and online_cutoff <= r['last_seen_at'] <= online_ceiling
                           and not presence_invisible_value(r['presence_invisible'])),  # Beta 99: janela com teto; Beta 91: BLOB virava 500
            # Beta 118 (500#305): visitante nao ve contribuicao — checkins/
            # donated ja iam zerados, mas war_points vazava o interno.
            'contribution': round((war_points.get(_as_text(r['username']), 0) if is_member else 0) + checkins + donated / CLUB_CONTRIBUTION_DONATED_COINS_PER_POINT, 1),
            **st,
        })
    member_rows.sort(key=lambda m: (-CLUB_ROLE_RANK.get(m['role'], 0), -m['rating'], m['username']))
    week_games = sum(m['week_games'] for m in member_rows)
    # Beta 139 (500#303): missao/relatorio SEMANAIS contam so a semana
    # corrente (seg-dom UTC, mesma janela da meta). Antes checkins
    # cumulativos e mensagens historicas fechavam a missao para sempre.
    # Check-in da semana vem do feed de eventos (kind='checkin'), que
    # tem timestamp; a coluna checkins do membro e cumulativa.
    _wk_start, _wk_end = _club_week_bounds(now)
    # Beta 318: total + semana fundidos numa SELECT so (SUM(CASE) com o
    # mesmo predicado CAST da semana; COALESCE da o 0 do COUNT antigo
    # no clube sem mensagens). Antes eram 2 COUNTs sequenciais no
    # mesmo detalhe do clube.
    # Beta 320 (latencia): o COUNT de check-ins da semana (club_events)
    # entra na mesma leitura via UNION ALL rotulado ('msg'/'chk') —
    # antes eram 2 SELECTs sequenciais no mesmo detalhe (a fusao da
    # Beta 318 + esta). Cada ramo e um agregado sem GROUP BY, entao
    # devolve exatamente 1 linha mesmo no clube vazio (COUNT/SUM = 0),
    # igual aos COUNTs antigos; predicados CAST, janela e filtro
    # club_id identicos nos dois ramos.
    # Ciclo 13: visitante/nucleo nao paga contagens mensagem/
    # check-in da semana (saem zeradas/adiadas no payload).
    _count_rows = conn.execute(
        "SELECT 'msg' AS k, COUNT(*) AS total_n, "
        "COALESCE(SUM(CASE WHEN CAST(sent_at AS TEXT) >= ? "
        "AND CAST(sent_at AS TEXT) < ? THEN 1 ELSE 0 END), 0) AS week_n, "
        "0 AS checkins_n FROM club_messages WHERE club_id = ? "
        "UNION ALL "
        "SELECT 'chk', 0, 0, COUNT(*) FROM club_events "
        "WHERE club_id = ? AND CAST(kind AS TEXT) = 'checkin' "
        "AND CAST(created_at AS TEXT) >= ? AND CAST(created_at AS TEXT) < ?",
        (_wk_start, _wk_end, club_id, club_id, _wk_start, _wk_end)).fetchall() if is_member and _want_util else []
    _msg_row = next((r for r in _count_rows if r['k'] == 'msg'), None)
    _chk_row = next((r for r in _count_rows if r['k'] == 'chk'), None)
    messages_total = _safe_int(_msg_row['total_n']) if _msg_row else 0
    week_messages = _safe_int(_msg_row['week_n']) if _msg_row else 0
    week_checkins = _safe_int(_chk_row['checkins_n']) if _chk_row else 0
    # Beta 106 (300#82): checkins_total já vem real do loop acima.
    # Atividade dos últimos 7 dias (partidas encerradas dos membros por dia).
    # Beta 72: uma consulta agregada em vez de uma por dia.
    activity_counts = {}
    if usernames and is_member:  # Ciclo 3 (Fase B5): visitante zera
        first_day = (now - datetime.timedelta(days=CLUB_ACTIVITY_LOOKBACK_DAYS)).strftime('%Y-%m-%d')
        # Ciclo 4: clube grande usa subquery (sem 2N binds); o JOIN
        # com users mantem o universo exato da lista (membro sem
        # conta nao entra, como no usernames mesclado).
        if len(usernames) > CLUB_MEMBER_IN_SUBQUERY_THRESHOLD:
            _member_in = ("(SELECT CAST(cm.username AS TEXT) FROM club_members cm "
                          "JOIN users u ON CAST(u.username AS TEXT) = CAST(cm.username AS TEXT) "
                          "WHERE cm.club_id = ?)")
            _activity_sql = f"""
                SELECT substr(CAST(updated_at AS TEXT), 1, 10) AS day, COUNT(*) AS n FROM games
                WHERE CAST(winner AS TEXT) IN ('white', 'black', 'draw')
                  AND substr(CAST(updated_at AS TEXT), 1, 10) >= ?
                  AND (CAST(white_user AS TEXT) IN {_member_in} OR CAST(black_user AS TEXT) IN {_member_in})
                GROUP BY substr(CAST(updated_at AS TEXT), 1, 10)
                """
            _activity_params = (first_day, club_id, club_id)
        else:
            marks = sql_placeholders(len(usernames))
            _activity_sql = f"""
                SELECT substr(CAST(updated_at AS TEXT), 1, 10) AS day, COUNT(*) AS n FROM games
                WHERE CAST(winner AS TEXT) IN ('white', 'black', 'draw')
                  AND substr(CAST(updated_at AS TEXT), 1, 10) >= ?
                  AND (CAST(white_user AS TEXT) IN ({marks}) OR CAST(black_user AS TEXT) IN ({marks}))
                GROUP BY substr(CAST(updated_at AS TEXT), 1, 10)
                """
            _activity_params = (first_day, *usernames, *usernames)
        for r in conn.execute(_activity_sql, _activity_params).fetchall():
            activity_counts[r['day']] = int(r['n'] or 0)
    activity = []
    for offset in range(CLUB_ACTIVITY_LOOKBACK_DAYS, -1, -1):
        day = (now - datetime.timedelta(days=offset)).strftime('%Y-%m-%d')
        activity.append({'day': day, 'games': activity_counts.get(day, 0)})
    streak = 0
    for item in reversed(activity):
        if item['games']:
            streak += 1
        elif item is not activity[-1]:
            break
    goal = max(CLUB_WEEKLY_GOAL_MIN,
               _safe_int(club['weekly_goal'], CLUB_WEEKLY_GOAL_DEFAULT))  # Beta 72
    week_key = _club_week_key(now)  # Beta 79: segunda-feira da semana (ver helper)
    missions = [
        {'key': 'week_games', 'progress': min(week_games, goal), 'goal': goal},
        {'key': 'checkins', 'progress': min(week_checkins, CLUB_MISSION_CHECKINS_GOAL), 'goal': CLUB_MISSION_CHECKINS_GOAL},  # Beta 139 (500#303)
        {'key': 'messages', 'progress': min(week_messages, CLUB_MISSION_MESSAGES_GOAL), 'goal': CLUB_MISSION_MESSAGES_GOAL},  # Beta 139 (500#303)
    ]
    achievements = [
        {'key': 'members5', 'unlocked': len(member_rows) >= CLUB_ACHIEVEMENT_MEMBERS_5},
        {'key': 'members10', 'unlocked': len(member_rows) >= CLUB_ACHIEVEMENT_MEMBERS_10},
        {'key': 'members25', 'unlocked': len(member_rows) >= CLUB_ACHIEVEMENT_MEMBERS_25},
        {'key': 'xp100', 'unlocked': _safe_int(club['xp'], 0) >= CLUB_ACHIEVEMENT_XP_100},  # Beta 80: texto não derruba o detalhe
        {'key': 'xp500', 'unlocked': _safe_int(club['xp'], 0) >= CLUB_ACHIEVEMENT_XP_500},
        {'key': 'trophy1', 'unlocked': _safe_int(club['trophies'], 0) >= CLUB_ACHIEVEMENT_TROPHY_1},
        {'key': 'trophy5', 'unlocked': _safe_int(club['trophies'], 0) >= CLUB_ACHIEVEMENT_TROPHY_5},
        {'key': 'chat50', 'unlocked': messages_total >= CLUB_ACHIEVEMENT_CHAT_50},
        {'key': 'active10', 'unlocked': week_games >= CLUB_ACHIEVEMENT_ACTIVE_10},
    ]
    # Beta 116 (#83/S4): guerras já sincronizadas no início do payload.
    wars = conn.execute(
        f"SELECT {_CLUB_WAR_ROW_COLUMNS} FROM club_wars WHERE CAST(club_a AS INTEGER) = ? OR CAST(club_b AS INTEGER) = ? ORDER BY id DESC LIMIT {CLUB_WAR_HISTORY_LIMIT}",
        (club_id, club_id)).fetchall() if _want_core else []
    # Ciclo 3 (Fase B1/B5): nao-membro nao monta guerra nenhuma
    # (saia None/[] mesmo); no slim, so a guerra atual vai completa
    # e o historico vai leve (oponente+placar, tudo que a tela le)
    # em 2 consultas em lote, em vez de ~8 SQL por guerra encerrada.
    # Chaves do historico seguem as mesmas, com vazios onde a tela
    # nao le (messages/member_stats/head_to_head/mvp).
    if not is_member or not _want_core:
        war_payloads = []
        current_war = None
    elif slim:
        _current_row = next(
            (w for w in wars
             if _as_text(w['status']) in ('pending', 'active')), None)
        current_war = (_club_war_payload(conn, _current_row, club_id,
                                         include_messages=True, id_cache=id_cache,
                                         viewer=username)  # Ciclo 16
                       if _current_row is not None else None)
        _history_rows = [w for w in wars
                         if _as_text(w['status'])
                         not in ('pending', 'active')
                         ][:CLUB_WAR_HISTORY_PAYLOAD_LIMIT]
        _opp_ids = sorted({_safe_int(w['club_b'])
                           if _safe_int(w['club_a']) == club_id
                           else _safe_int(w['club_a'])
                           for w in _history_rows})
        _opponents = {}
        if _opp_ids:
            _marks = sql_placeholders(len(_opp_ids))
            _opponents = {_safe_int(r['id']): r for r in conn.execute(
                "SELECT id, name, badge_id, tag FROM clubs "
                f"WHERE id IN ({_marks})", _opp_ids).fetchall()}
        _scores = {}
        if _history_rows:
            _war_ids = [_safe_int(w['id']) for w in _history_rows]
            _marks = sql_placeholders(len(_war_ids))
            for _r in conn.execute(
                    "SELECT wid, COALESCE(SUM(a), 0) AS a, "
                    "COALESCE(SUM(b), 0) AS b, COUNT(*) AS n FROM ("
                    "SELECT CAST(war_id AS INTEGER) AS wid, "
                    "MAX(points_a) AS a, MAX(points_b) AS b "
                    "FROM club_war_games "
                    f"WHERE CAST(war_id AS INTEGER) IN ({_marks}) "
                    "GROUP BY CAST(war_id AS INTEGER), "
                    "CAST(game_id AS TEXT)) AS dedup GROUP BY wid",
                    _war_ids).fetchall():
                _scores[_safe_int(_r['wid'])] = (
                    _finite_float(_r['a']), _finite_float(_r['b']),
                    _safe_int(_r['n']))
        war_payloads = [current_war] if current_war else []
        for _w in _history_rows:
            _mine_a = _safe_int(_w['club_a']) == club_id
            _opp_id = (_safe_int(_w['club_b']) if _mine_a
                       else _safe_int(_w['club_a']))
            _opp = _opponents.get(_opp_id)
            _sa, _sb, _games = _scores.get(_safe_int(_w['id']),
                                           (0.0, 0.0, 0))
            war_payloads.append({
                'id': _w['id'], 'status': _as_text(_w['status']),
                'friendly': bool(_safe_int(_w['friendly'], 0)),
                'duration_hours': _safe_int(
                    _w['duration_hours'], CLUB_WAR_DURATION_DEFAULT_HOURS),
                'starts_at': _as_text(_w['starts_at']),
                'ends_at': _as_text(_w['ends_at']),
                'created_by': _as_text(_w['created_by']),
                'created_by_display_name': '',
                'opponent': {
                    'id': _opp_id,
                    'name': _as_text(_opp['name']) if _opp else '?',
                    'badge_id': _safe_int(_opp['badge_id'], 1)
                    if _opp else 1,
                    'tag': _as_text(_opp['tag']) if _opp else ''},
                'score': _sa if _mine_a else _sb,
                'opponent_score': _sb if _mine_a else _sa,
                'games': _games, 'mvp': None, 'mvp_display_name': None,
                'member_stats': [],
                'winner_club_id': (
                    _safe_int(_w['winner_club_id'])
                    if _safe_int(_w['winner_club_id']) in
                    (_safe_int(_w['club_a']), _safe_int(_w['club_b']))
                    else None),
                'is_challenger': _mine_a, 'messages': [],
                'head_to_head': {'wins': 0, 'losses': 0, 'draws': 0},
            })
    else:
        war_payloads = [_club_war_payload(conn, war, club_id, include_messages=is_member, id_cache=id_cache, viewer=username) for war in wars]  # Ciclo 16: bloqueio
        current_war = next((w for w in war_payloads if w['status'] in ('pending', 'active')), None)
    season = 0
    if is_member and _want_util:  # Ciclo 3 (Fase B5): visitante 0.0
        season = conn.execute("""
            -- Beta 125: gemea TEXT+BLOB nao dobra os pontos da temporada.
            SELECT COALESCE(SUM(pts), 0) AS pts FROM (
                SELECT MAX(CASE WHEN CAST(w.club_a AS INTEGER) = ? THEN wg.points_a ELSE wg.points_b END) AS pts
                FROM club_war_games wg JOIN club_wars w ON CAST(w.id AS INTEGER) = CAST(wg.war_id AS INTEGER)
                WHERE (CAST(w.club_a AS INTEGER) = ? OR CAST(w.club_b AS INTEGER) = ?)
                  AND substr(CAST(wg.counted_at AS TEXT), 1, 7) = ?
                GROUP BY CAST(wg.war_id AS INTEGER), CAST(wg.game_id AS TEXT)
            ) AS season_games
        """, (club_id, club_id, club_id, now.strftime('%Y-%m'))).fetchone()['pts']
    # Beta 129 (500#271): enquetes/eventos/torneios sao internos.
    polls = []
    # Beta 131 (500#299): TODAS as abertas entram (o teto de criacao
    # ja e CLUB_OPEN_POLLS_LIMIT=5) — com LIMIT 3 a 4a/5a aberta
    # ficava invisivel e sem voto. Encerradas: so as 3 recentes,
    # como historico, sem esconder aberta nenhuma.
    _poll_rows = []
    if is_member and _want_util:
        _poll_rows = conn.execute(
            f"SELECT {_CLUB_POLL_ROW_COLUMNS} FROM club_polls WHERE club_id = ? "
            "AND CAST(status AS TEXT) = 'open' ORDER BY id DESC",
            (club_id,)).fetchall()
        _poll_rows += conn.execute(
            f"SELECT {_CLUB_POLL_ROW_COLUMNS} FROM club_polls WHERE club_id = ? "
            "AND COALESCE(CAST(status AS TEXT), '') != 'open' "
            f"ORDER BY id DESC LIMIT {CLUB_CLOSED_POLLS_PAYLOAD_LIMIT}",
            (club_id,)).fetchall()
        _poll_rows.sort(key=lambda r: _safe_int(r['id']), reverse=True)
    _poll_ids = player_identities(conn, [r['created_by'] for r in _poll_rows], cache=id_cache)  # Beta 294
    # Ciclo 3 (Fase B2): votos de todas as enquetes em 2 consultas
    # (antes 2 por enquete), payload identico — mesmo GROUP BY e
    # mesmo COUNT DISTINCT (Beta 119). poll_id em BLOB nao casava o
    # WHERE poll_id = ? antigo e segue fora (tipo nao-numerico).
    _poll_votes = {}
    _my_votes = {}
    if _poll_rows:
        _pids = [_safe_int(r['id']) for r in _poll_rows]
        _marks = sql_placeholders(len(_pids))
        for _v in conn.execute(
                "SELECT poll_id, option_index, "
                "COUNT(DISTINCT CAST(username AS TEXT)) AS n "
                "FROM club_poll_votes "
                f"WHERE poll_id IN ({_marks}) "
                "GROUP BY poll_id, option_index", _pids).fetchall():
            if isinstance(_v['poll_id'], (int, float)) and \
                    not isinstance(_v['poll_id'], bool) and \
                    float(_v['poll_id']).is_integer():
                _poll_votes.setdefault(
                    _safe_int(_v['poll_id']), []).append(_v)
        if username:
            for _v in conn.execute(
                    "SELECT poll_id, option_index FROM club_poll_votes "
                    f"WHERE poll_id IN ({_marks}) "
                    "AND CAST(username AS TEXT) = CAST(? AS TEXT)",
                    (*_pids, username)).fetchall():
                if isinstance(_v['poll_id'], (int, float)) and \
                        not isinstance(_v['poll_id'], bool) and \
                        float(_v['poll_id']).is_integer():
                    _my_votes.setdefault(_safe_int(_v['poll_id']), _v)
    for poll in _poll_rows:
        # Beta 72: options corrompidas viram lista vazia; votos agregados.
        options = [o for o in _safe_json_list(poll['options']) if isinstance(o, str)]
        votes = [0] * len(options)
        for vote in _poll_votes.get(_safe_int(poll['id']), []):
            option_index = _safe_int(vote['option_index'], -1)  # Beta 80: usar o saneado (texto passava na checagem e quebrava no índice)
            if 0 <= option_index < len(votes):
                votes[option_index] += _safe_int(vote['n'], 0)
        my_vote_row = _my_votes.get(_safe_int(poll['id']))
        # Beta 89: voto cru vazava texto; saneado, inválido volta a None.
        _my_vote = _safe_int(my_vote_row['option_index'], -1) if my_vote_row else -1
        my_vote = _my_vote if 0 <= _my_vote < len(options) else None  # Beta 117
        # Beta 108 (300#110): enquete aberta há mais de 30 dias (ou com
        # data corrompida) aparece encerrada — o voto já recusa nessas
        # condições; sem isto a tela mostrava enquete "aberta" eterna.
        poll_status = _as_text(poll['status'])
        # Beta 116 (S7): _timestamp_expired é fail-closed também para
        # created_at no futuro (enquete nunca expirava) e decodifica BLOB.
        if poll_status == 'open' and _timestamp_expired(
                poll['created_at'], days=CLUB_POLL_MAX_AGE_DAYS):
            poll_status = 'closed'
        polls.append({'id': poll['id'], 'question': _as_text(poll['question']), 'options': options,  # Beta 94
                      'votes': votes, 'my_vote': my_vote, 'status': poll_status,  # Beta 94/108
                      'created_by': _as_text(poll['created_by']),  # Beta 94
                      'created_by_display_name': display_name_of(_poll_ids, poll['created_by'])})  # Beta 294
    events = []
    # Beta 129 (500#300): busca com folga e filtra data valida em Python
    # — starts_at corrompido ('zzz') ocupava o LIMIT e escondia o real.
    _event_rows = []
    if is_member and _want_util:
        # Beta 131: janela bilateral ANTES do LIMIT — evento passado
        # (ou futuro absurdo alem do teto de criacao) ocupava as 50
        # linhas e escondia o proximo evento real. A validacao em
        # Python abaixo continua (starts_at corrompido nao passa).
        _event_horizon = now + datetime.timedelta(
            days=CLUB_EVENT_MAX_AHEAD_DAYS)
        for _ev in conn.execute(
                f"SELECT {_CLUB_EVENT_ROW_COLUMNS} FROM club_calendar_events WHERE club_id = ? "
                "AND CAST(starts_at AS TEXT) >= ? "
                "AND CAST(starts_at AS TEXT) <= ? "
                f"ORDER BY CAST(starts_at AS TEXT) ASC LIMIT {CLUB_EVENTS_PAYLOAD_FETCH_LIMIT}",
                (club_id, now.strftime('%Y-%m-%d %H:%M:%S'),
                 _event_horizon.strftime('%Y-%m-%d %H:%M:%S'))).fetchall():
            _when = _club_parse_text(_as_text(_ev['starts_at']))
            if _when is not None and now <= _when <= _event_horizon:
                _event_rows.append((_when, _ev))
        _event_rows.sort(key=lambda pair: pair[0])
    # Ciclo 3 (Fase B3): RSVPs de todos os eventos em 1 consulta
    # (antes 3 por evento + identidades por evento), payload
    # identico: mesma ordem por username, mesmo corte de 100,
    # total distinto e i_am_going fora do corte (Beta 108/125).
    # event_id em BLOB nao casava o WHERE antigo e segue fora.
    _shown_events = _event_rows[:CLUB_EVENTS_PAYLOAD_LIMIT]
    _rsvps_by_event = {}
    _rsvp_seen = {}
    if _shown_events:
        _eids = [_safe_int(ev['id']) for _when, ev in _shown_events]
        _marks = sql_placeholders(len(_eids))
        for _r in conn.execute(
                "SELECT event_id, CAST(username AS TEXT) AS username "
                "FROM club_event_rsvps "
                f"WHERE event_id IN ({_marks}) "
                "AND CAST(status AS TEXT) = 'going' "
                "ORDER BY event_id, username", _eids).fetchall():
            if not isinstance(_r['event_id'], (int, float)) or \
                    isinstance(_r['event_id'], bool) or \
                    not float(_r['event_id']).is_integer():
                continue
            _eid = _safe_int(_r['event_id'])
            _names = _rsvps_by_event.setdefault(_eid, [])
            _seen = _rsvp_seen.setdefault(_eid, set())
            _name = _as_text(_r['username'])
            if _name not in _seen:
                _seen.add(_name)
                _names.append(_name)
    _ev_ids = player_identities(
        conn,
        [_as_text(ev['created_by']) for _when, ev in _shown_events]
        + [name for _when, ev in _shown_events
           for name in _rsvps_by_event.get(_safe_int(ev['id']), [])
           [:CLUB_EVENT_GOING_PAYLOAD_LIMIT]], cache=id_cache)  # Beta 294
    for _when, event in _shown_events:
        _all_going = _rsvps_by_event.get(_safe_int(event['id']), [])
        _going = _all_going[:CLUB_EVENT_GOING_PAYLOAD_LIMIT]
        events.append({'id': event['id'], 'title': _as_text(event['title']),  # Beta 94
                       'starts_at': _as_text(event['starts_at']), 'created_by': _as_text(event['created_by']),  # Beta 94
                       'created_by_display_name': display_name_of(_ev_ids, event['created_by']),  # Beta 294
                       # Ciclo 3 (Fase A): no slim, going duplica
                       # going_details e sai vazio (chave presente).
                       'going': [] if slim else list(_going),
                       'going_details': [{'username': name,
                                          'display_name': display_name_of(_ev_ids, name),
                                          'active_banner': banner_of(_ev_ids, name)}
                                         for name in _going],  # Beta 294
                       'going_count': len(_all_going),  # Beta 108 (300#111)
                       'i_am_going': bool(username
                                          and username in _all_going)})
    # Beta 108 (300#112): encerra torneios vencidos antes de montar a
    # lista (status 'finished' de verdade, não só na exibição).
    # Ciclo 13: so com utilities (torneio adiado nao expira aqui).
    if _want_util:
        _club_finish_expired_tournaments(conn, club_id, now)
    # Ciclo 12 (payload): torneios exibidos (ate 3) numa varredura
    # so na janela uniao, em vez de uma varredura por torneio com
    # NOT EXISTS. Cada partida pontua so no PRIMEIRO torneio do
    # clube que a cobre (Beta 146): o MIN(id) dos torneios que
    # cobrem a partida diz qual e; se nao for um dos exibidos, nao
    # pontua em nenhum exibido — mesma regra do NOT EXISTS antigo.
    # Agregacao toda em SQL foi medida pior (auditoria); pontos em
    # Python como antes. Clube grande usa subquery de membros (sem
    # 2N binds, molde da atividade/recentes).
    _tourney_rows = (conn.execute(
        f"SELECT {_CLUB_TOURNAMENT_ROW_COLUMNS} FROM club_tournaments "
        f"WHERE club_id = ? ORDER BY id DESC "
        f"LIMIT {CLUB_TOURNAMENTS_PAYLOAD_LIMIT}",
        (club_id,)).fetchall() if is_member and _want_util else [])  # Beta 129
    _points_by_tourney = {_safe_int(t['id']): {}
                          for t in _tourney_rows}
    if _tourney_rows and usernames:
        if len(usernames) > CLUB_MEMBER_IN_SUBQUERY_THRESHOLD:
            _tourney_in = (
                "(SELECT CAST(cm.username AS TEXT) FROM club_members cm "
                "JOIN users u ON CAST(u.username AS TEXT) "
                "= CAST(cm.username AS TEXT) WHERE cm.club_id = ?)")
            _tourney_in_params = (club_id, club_id)
        else:
            _tourney_in = f"({sql_placeholders(len(usernames))})"
            _tourney_in_params = (*usernames, *usernames)
        # Janela uniao em texto: inicio menor/fim maior dos
        # exibidos. starts/ends sujos (NULL/BLOB) viram texto aqui
        # so p/ limitar a varredura; quem decide a cobertura e o
        # MIN(id) com os CAST de sempre.
        _union_start = min(_as_text(t['starts_at'])
                           for t in _tourney_rows)
        _union_end = max(_as_text(t['ends_at'])
                         for t in _tourney_rows)
        _seen_tourney_games = set()  # Beta 125: gemea nao pontua 2x
        for r in conn.execute(f"""
                SELECT CAST(id AS TEXT) AS gid, white_user, black_user,
                       winner, status,
                       (SELECT MIN(CAST(earlier.id AS INTEGER))
                        FROM club_tournaments earlier
                        WHERE CAST(earlier.club_id AS INTEGER)
                              = CAST(? AS INTEGER)
                          AND CAST(games.created_at AS TEXT)
                              >= CAST(earlier.starts_at AS TEXT)
                          AND CAST(games.updated_at AS TEXT)
                              <= CAST(earlier.ends_at AS TEXT))
                           AS first_tourney_id,
                       -- Beta 289 (500#321): meios-lances no SQL,
                       -- sem parsear o historico JSON (idem guerra).
                       (CASE WHEN ((LENGTH(CAST(history AS TEXT)) - LENGTH(REPLACE(CAST(history AS TEXT), '"uci"', ''))) / 5) >= (CASE WHEN CAST(history AS TEXT) LIKE '["%' THEN ((LENGTH(CAST(history AS TEXT)) - LENGTH(REPLACE(CAST(history AS TEXT), '","', ''))) / 3) + ((LENGTH(CAST(history AS TEXT)) - LENGTH(REPLACE(CAST(history AS TEXT), '", "', ''))) / 4) + 1 ELSE 0 END) THEN ((LENGTH(CAST(history AS TEXT)) - LENGTH(REPLACE(CAST(history AS TEXT), '"uci"', ''))) / 5) ELSE (CASE WHEN CAST(history AS TEXT) LIKE '["%' THEN ((LENGTH(CAST(history AS TEXT)) - LENGTH(REPLACE(CAST(history AS TEXT), '","', ''))) / 3) + ((LENGTH(CAST(history AS TEXT)) - LENGTH(REPLACE(CAST(history AS TEXT), '", "', ''))) / 4) + 1 ELSE 0 END) END)
                       AS history_plies
                FROM games
                WHERE CAST(game_type AS TEXT) = 'pvp'
                  AND CAST(winner AS TEXT) IN ('white', 'black', 'draw')
                  AND CAST(status AS TEXT) IN ('checkmate','stalemate','insufficient_material','dead_position','seventy_five_moves','fivefold_repetition','threefold_repetition','fifty_moves','draw_agreed','draw','resigned','timeout','finished')
                  AND CAST(white_user AS TEXT) IN {_tourney_in}
                  AND CAST(black_user AS TEXT) IN {_tourney_in}
                  AND CAST(white_user AS TEXT) != CAST(black_user AS TEXT)
                  AND CAST(created_at AS TEXT) >= CAST(? AS TEXT)
                  AND CAST(updated_at AS TEXT) <= CAST(? AS TEXT)
                """, (club_id, *_tourney_in_params,
                      _union_start, _union_end)).fetchall():
            if r['gid'] in _seen_tourney_games:
                continue
            _seen_tourney_games.add(r['gid'])
            points = _points_by_tourney.get(
                _safe_int(r['first_tourney_id'], -1))
            if points is None:
                continue
            if _safe_int(r['history_plies']) < _club_war_min_plies(r['status']):  # Beta 289 (500#321)
                continue  # Beta 146 (500#301): resign de 1 lance nao pontua
            _wu, _bu = _as_text(r['white_user']), _as_text(r['black_user'])  # Beta 100: BLOB derrubava o detalhe do clube com 500
            _winner = _as_text(r['winner'])  # Beta 102: empate em BLOB virava vitória das pretas
            if _winner == 'draw':
                points[_wu] = points.get(_wu, 0) + CLUB_TOURNAMENT_DRAW_POINTS
                points[_bu] = points.get(_bu, 0) + CLUB_TOURNAMENT_DRAW_POINTS
            else:
                winner_user = _wu if _winner == 'white' else _bu
                points[winner_user] = points.get(winner_user, 0) + CLUB_TOURNAMENT_WIN_POINTS
    tournaments = []
    for tourney in _tourney_rows:
        points = _points_by_tourney[_safe_int(tourney['id'])]
        _t_ids = player_identities(conn, list(points), cache=id_cache)  # Beta 294
        standings = sorted(
            ({'username': u, 'points': p,
              'display_name': display_name_of(_t_ids, u),  # Beta 294
              'active_banner': banner_of(_t_ids, u)} for u, p in points.items()),
            key=lambda item: (-item['points'], item['username']))[:CLUB_TOURNAMENT_STANDINGS_LIMIT]
        tournaments.append({'id': tourney['id'], 'name': _as_text(tourney['name']),  # Beta 94
                            'starts_at': _as_text(tourney['starts_at']), 'ends_at': _as_text(tourney['ends_at']),  # Beta 94
                            'status': _as_text(tourney['status']), 'standings': standings})  # Beta 100
    # Beta 72: feed de auditoria é interno; não-membro recebe vazio.
    # Beta 142 (500#306): detail fora do payload — a tela so mostra
    # kind/actor e o detail carrega snapshot interno (alvo do kick,
    # campos de settings, valor doado) que membro comum nao precisa
    # receber. O detail segue no banco p/ os tetos anti-farm.
    # Ciclo 4: slim le so os 10 que manda (antes lia 20 e resolvia
    # identidades de 20 atores p/ exibir 10); sem slim, 20 como sempre.
    _feed_limit = (CLUB_FEED_SLIM_PAYLOAD_LIMIT if slim
                   else CLUB_FEED_PAYLOAD_LIMIT)
    _feed_rows = (conn.execute(
        "SELECT actor, kind, created_at FROM club_events WHERE club_id = ? "
        f"ORDER BY id DESC LIMIT {_feed_limit}", (club_id,)).fetchall()
        if is_member and _want_util else [])
    _feed_ids = player_identities(conn, [r['actor'] for r in _feed_rows], cache=id_cache)  # Beta 294
    feed = [{'actor': _as_text(r['actor']),
             'actor_display_name': display_name_of(_feed_ids, r['actor']),  # Beta 294
             'kind': _as_text(r['kind']),
             'created_at': _as_text(r['created_at'])} for r in _feed_rows]
    live_games, recent_games = [], []
    if usernames and is_member:  # Beta 72: ids de partidas são internos
        # Ciclo 4: idem atividade — subquery acima do limiar.
        if len(usernames) > CLUB_MEMBER_IN_SUBQUERY_THRESHOLD:
            _games_in = ("(SELECT CAST(cm.username AS TEXT) FROM club_members cm "
                         "JOIN users u ON CAST(u.username AS TEXT) = CAST(cm.username AS TEXT) "
                         "WHERE cm.club_id = ?)")
            _games_params = (club_id, club_id)
        else:
            _games_in = f"({sql_placeholders(len(usernames))})"
            _games_params = (*usernames, *usernames)
        _seen_live = set()  # Beta 125: gemea nao lista a partida 2x
        for r in conn.execute(f"""
                SELECT id, white_user, black_user, status, winner, updated_at FROM games
                WHERE (CAST(white_user AS TEXT) IN {_games_in} OR CAST(black_user AS TEXT) IN {_games_in})
                  AND CAST(status AS TEXT) = 'active' AND CAST(updated_at AS TEXT) <= datetime('now', '+{CLUB_PAYLOAD_GAMES_FUTURE_TOLERANCE_DAYS} day') ORDER BY CAST(updated_at AS TEXT) DESC LIMIT {CLUB_LIVE_GAMES_PAYLOAD_LIMIT}  -- Beta 124 idem
                """, _games_params).fetchall():
            if _as_text(r['id']) in _seen_live:
                continue
            _seen_live.add(_as_text(r['id']))
            # Beta 294: o comentario da Beta 125 engolia o white_user
            # na mesma linha (clube mostrava '- x pretas').
            live_games.append({'id': _as_text(r['id']),
                               'white_user': _as_text(r['white_user']),
                               'black_user': _as_text(r['black_user']), 'status': _as_text(r['status']),
                               'winner': _as_text(r['winner']), 'updated_at': _as_text(r['updated_at'])})
        _seen_recent = set()  # Beta 125 idem
        for r in conn.execute(f"""
                SELECT id, white_user, black_user, status, winner, updated_at FROM games
                WHERE (CAST(white_user AS TEXT) IN {_games_in} OR CAST(black_user AS TEXT) IN {_games_in})
                  AND CAST(winner AS TEXT) IN ('white', 'black', 'draw') AND CAST(updated_at AS TEXT) <= datetime('now', '+{CLUB_PAYLOAD_GAMES_FUTURE_TOLERANCE_DAYS} day')
                ORDER BY CAST(updated_at AS TEXT) DESC LIMIT {CLUB_RECENT_GAMES_PAYLOAD_LIMIT}  -- Beta 124 idem
                """, _games_params).fetchall():
            if _as_text(r['id']) in _seen_recent:
                continue
            _seen_recent.add(_as_text(r['id']))
            recent_games.append({'id': _as_text(r['id']),  # Beta 125/294 idem
                                 'white_user': _as_text(r['white_user']),
                                 'black_user': _as_text(r['black_user']), 'status': _as_text(r['status']),
                                 'winner': _as_text(r['winner']), 'updated_at': _as_text(r['updated_at'])})
    # Beta 294: jogos do clube com nome/capa atuais dos dois lados.
    _games_ids = player_identities(conn, [g[k] for g in live_games + recent_games
                                          for k in ('white_user', 'black_user')], cache=id_cache)
    for _g in live_games + recent_games:
        _g['white_display_name'] = display_name_of(_games_ids, _g['white_user'])
        _g['black_display_name'] = display_name_of(_games_ids, _g['black_user'])
        _g['white_banner'] = banner_of(_games_ids, _g['white_user'])
        _g['black_banner'] = banner_of(_games_ids, _g['black_user'])
        _g['white_frame'] = frame_of(_games_ids, _g['white_user'])  # Beta 294
        _g['black_frame'] = frame_of(_games_ids, _g['black_user'])
    pinned = None
    # Beta 80: a fixada é conteúdo interno do clube — não-membro de clube
    # público lia a mensagem sem entrar (a Beta 79 fechou o histórico, não ela).
    if is_member and _want_core and club['pinned_message_id']:
        row = conn.execute(
            "SELECT id, sender, content, sent_at FROM club_messages WHERE id = ? AND club_id = ?",
            (club['pinned_message_id'], club_id)).fetchone()
        # Ciclo 13: fixada de quem o viewer bloqueou some p/ ele,
        # como a pagina do chat (conteudo nao vaza pela fixada).
        if row and conn.execute(
                "SELECT 1 FROM user_blocks WHERE "
                "CAST(blocker AS TEXT) = CAST(? AS TEXT) AND "
                "CAST(blocked AS TEXT) = CAST(? AS TEXT)",
                (username, _as_text(row['sender']))).fetchone():
            row = None
        _pin_ids = player_identities(conn, [row['sender']], cache=id_cache) if row else {}  # Beta 294
        pinned = ({'id': row['id'], 'sender': _as_text(row['sender']),
                   'sender_display_name': display_name_of(_pin_ids, row['sender']),  # Beta 294
                   'sender_name_effect': name_effect_of(_pin_ids, row['sender']),  # Beta 358 juiz 2
                   'content': _as_text(row['content']),  # Beta 94: dict(row) cru derrubava com BLOB
                   'sent_at': _as_text(row['sent_at'])} if row else None)
    created = _club_parse_text(club['created_at'])
    # Beta 138 (500#229): nao-membro de clube publico recebe so o
    # cartao de visita. Antes o extra vazava ranking interno,
    # contribuicoes, estudos, hall, presenca online, atividade,
    # missoes, guerras e relatorio semanal. Membro: payload igual.
    # Campos seguem presentes (zerados/vazios) p/ a tela nao quebrar.
    # Chaves internas seguem presentes zeradas (contrato da tela e
    # dos testes antigos), sem os valores reais.
    # Ciclo 3 (Fase A): no slim, members_stats acompanha a janela
    # EXIBIDA (usernames da pagina, na ordem dela — empate de rating
    # nao desencontra stats x membro) e nao-membro recebe [] (a tela
    # ja renderiza zeros sem stat). Sem slim: corte de 500 de sempre.
    if slim and not is_member:
        _public_member_rows = []
    elif slim and members_window is not None and not _want_util:
        # Ciclo 13: nucleo sem utilities — stats so da janela,
        # mesmos valores/projection do slim (pagina de membros).
        _public_member_rows = _club_members_stats_page(
            conn, club_id, role,
            [{'username': _u} for _u in members_window])
    elif slim and members_window is not None:
        _rows_by_name = {m['username']: m for m in member_rows}
        _public_member_rows = [_rows_by_name[name]
                               for name in members_window
                               if name in _rows_by_name]
    elif is_member:
        _public_member_rows = member_rows[:CLUB_MEMBERS_PAYLOAD_LIMIT]
    else:
        _public_member_rows = [
            {'username': m['username'], 'role': m['role'],
             'display_name': m['display_name'],
             'active_banner': m['active_banner'],  # Beta 294
             'active_frame': m.get('active_frame', ''),
             'active_name_effect': m.get('active_name_effect', ''),
             'rating': m['rating'], 'nickname': m['nickname'],
             'title': m['title'], 'joined_at': '', 'checkins': 0,
             'donated': 0, 'online': False,  # Beta 141: sem last_seen_at
             'contribution': 0, 'games': 0, 'wins': 0, 'draws': 0,
             'losses': 0, 'week_games': 0, 'studies': 0}
            for m in member_rows[:CLUB_MEMBERS_PAYLOAD_LIMIT]]
    # Ciclo 3 (Fase A duplicacoes): rankings internos no slim vao
    # projetados no que a tela le (nome/capa/metrica); sem slim, a
    # linha cheia de sempre.
    def _ranking_rows(rows, metric):
        if not slim:
            return rows
        return [{'username': m['username'],
                 'display_name': m['display_name'],
                 'active_banner': m['active_banner'],
                 'active_name_effect': m.get(
                     'active_name_effect', ''),
                 metric: m[metric]} for m in rows]
    # Beta 294: fundador/destaque/recordes/bans com nome atual.
    # Ciclo 5: records via _records_from_rows (mesma conta do patch
    # de kick/join; empate = primeiro da ordem cargo/rating/nome).
    _misc_ids = (player_identities(conn, [_as_text(club['founder']) or _as_text(club['leader']),
                                         _as_text(club['featured_member'])], cache=id_cache)
                 if _want_core else {})
    _ban_rows = (conn.execute(
        f"SELECT username, banned_by FROM club_bans WHERE club_id = ? ORDER BY username LIMIT {CLUB_BANS_PAYLOAD_LIMIT}",
        (club_id,)).fetchall() if _club_is_officer(role) and _want_mgmt else [])
    _ban_ids = player_identities(conn, [r['username'] for r in _ban_rows]
                                 + [r['banned_by'] for r in _ban_rows], cache=id_cache)
    # Ciclo 4: followers + is_following numa consulta so (eram 2).
    _follow_row = conn.execute(
        "SELECT COUNT(*) AS n, COALESCE(SUM(CASE WHEN "
        "CAST(username AS TEXT) = CAST(? AS TEXT) THEN 1 ELSE 0 END), 0) "
        "AS mine FROM club_follows WHERE club_id = ?",
        (username, club_id)).fetchone() if _want_core else None
    _extra = {
        'my_role': _as_text(role) if role else None,  # Beta 100: defesa em profundidade
        # Beta 118 (500#309): valores fora do dominio nao vao ao payload
        # (xp/trofeus/temporada negativos, max_members absurdo).
        'level': _club_level(club['xp']), 'xp': max(0, _safe_int(club['xp'], 0)),
        'xp_next_level': (_club_level(club['xp'])) * CLUB_XP_PER_LEVEL,
        'trophies': max(0, _safe_int(club['trophies'], 0)), 'division': _club_division(club['trophies']),
        'season_points': max(0.0, _finite_float(season)) if is_member else 0.0,  # Beta 85/138
        'announcement': _as_text(club['announcement']) if is_member else '', 'pinned_message': pinned,  # Beta 94/138
        'welcome_message': _as_text(club['welcome_message']), 'rules': _as_text(club['rules']),  # Beta 94
        'slogan': _as_text(club['slogan']), 'tag': _as_text(club['tag']),  # Beta 94
        'accent': _as_text(club['accent']) or 'amber',  # Beta 94
        'treasury': max(0, _safe_int(club['treasury'])) if is_member else 0,  # Beta 72/118
        'max_members': _club_effective_max_members(
            club['xp'], club['max_members']),  # Beta 352: base + bonus do nivel
        'base_max_members': max(CLUB_MIN_MAX_MEMBERS,
                           min(CLUB_MAX_MEMBERS_SANE_CAP,
                               _safe_int(club['max_members'],
                                         CLUB_DEFAULT_MAX_MEMBERS)
                               or CLUB_DEFAULT_MAX_MEMBERS)),
        'xp_in_level': max(0, _safe_int(club['xp'], 0)) % CLUB_XP_PER_LEVEL,
        'xp_for_next_level': CLUB_XP_PER_LEVEL,
        'level_bonus_slots': _club_level_bonus_slots(club['xp']),
        'recruiting_open': bool(_safe_int(club['recruiting_open'], 0)),  # Beta 90
        # Beta 116 (S5): goal_claimed_week em BLOB não casava a semana.
        'weekly_goal': goal if is_member else 0, 'goal_claimed': is_member and _as_text(club['goal_claimed_week']) == week_key,  # Beta 138
        'founder': _as_text(club['founder']) or _as_text(club['leader']),  # Beta 94
        'founder_display_name': display_name_of(_misc_ids, _as_text(club['founder']) or _as_text(club['leader'])),  # Beta 294
        'founder_banner': banner_of(_misc_ids, _as_text(club['founder']) or _as_text(club['leader'])),  # Beta 294
        'featured_member': _as_text(club['featured_member']) if is_member else '',  # Beta 94/138
        'featured_display_name': display_name_of(_misc_ids, club['featured_member']) if is_member else '',  # Beta 294
        'featured_banner': banner_of(_misc_ids, club['featured_member']) if is_member else '',  # Beta 294
        'age_days': max(0, (now - created).days) if created else 0,
        'invite_code': _as_text(club['invite_code']) if _club_is_officer(role) else None,  # Beta 94
        # Beta 160 (500#225): so oficial ve vencimento/usos restantes
        # (sabe quando girar); nao-oficial recebe None, sem oraculo.
        'invite_code_expires_at': (_club_invite_code_expires_text(
            _club_parse_text(_as_text(club['invite_code_created_at']).strip()))
            if _club_is_officer(role) else None),
        'invite_code_uses_remaining': (
            _club_invite_code_uses_remaining(club)
            if _club_is_officer(role) else None),
        'officer_notes': _as_text(club['officer_notes']) if _club_is_officer(role) else None,  # Beta 94
        'watchlist': _as_text(club['watchlist']) if _club_is_officer(role) else None,  # Beta 94
        'members_stats': _public_member_rows,  # Beta 107 (300#81); Beta 138 (500#229): nao-membro so o basico
        'members_total': len(member_rows),  # Beta 107 (300#81): total real, mesmo com a lista cortada
        'members_truncated': len(member_rows) > CLUB_MEMBERS_PAYLOAD_LIMIT,  # Beta 107 (300#81)
        'internal_ranking': _ranking_rows(sorted(member_rows, key=lambda m: (-m['rating'], m['username']))[:CLUB_INTERNAL_RANKING_LIMIT], 'rating') if is_member else [],  # Beta 138
        'top_contributors': _ranking_rows(sorted(member_rows, key=lambda m: (-m['contribution'], m['username']))[:CLUB_TOP_CONTRIBUTORS_LIMIT], 'contribution') if is_member else [],  # Beta 138
        'study_ranking': _ranking_rows(sorted(member_rows, key=lambda m: (-m['studies'], m['username']))[:CLUB_STUDY_RANKING_LIMIT], 'studies') if is_member else [],  # Beta 138
        'hall_of_fame': _ranking_rows(sorted(member_rows, key=lambda m: (-m['wins'], m['username']))[:CLUB_HALL_OF_FAME_LIMIT], 'wins') if is_member else [],  # Beta 138
        'records': _records_from_rows(member_rows, is_member=is_member),
        'online_count': sum(1 for m in member_rows if m['online']) if is_member else 0,  # Beta 138
        'week_games': week_games if is_member else 0, 'activity': activity if is_member else [{'day': a['day'], 'games': 0} for a in activity], 'streak_days': streak if is_member else 0,  # Beta 138
        'missions': missions if is_member else [{'key': m['key'], 'progress': 0, 'goal': m['goal']} for m in missions], 'achievements': achievements if is_member else [{'key': a['key'], 'unlocked': False} for a in achievements],  # Beta 138
        'current_war': current_war if is_member else None,  # Beta 138
        'war_history': [w for w in war_payloads if w['status'] not in ('pending', 'active')][:CLUB_WAR_HISTORY_PAYLOAD_LIMIT] if is_member else [],  # Beta 138
        'polls': polls, 'events': events, 'tournaments': tournaments,
        # Ciclo 3 (Fase A): tela mostra 10 do feed; slim manda 10.
        'feed': feed[:CLUB_FEED_SLIM_PAYLOAD_LIMIT] if slim else feed,
        'live_games': live_games, 'recent_games': recent_games,
        'followers': _safe_int(_follow_row['n']) if _follow_row else 0,
        'is_following': bool(username and _follow_row
                             and _safe_int(_follow_row['mine']) > 0),
        'bans': [{'username': _as_text(r['username']),
                  'display_name': display_name_of(_ban_ids, r['username']),  # Beta 294
                  'active_banner': banner_of(_ban_ids, r['username']),  # Beta 294
                  'banned_by': _as_text(r['banned_by']),
                  'banned_by_display_name': display_name_of(_ban_ids, r['banned_by'])}  # Beta 294
                 for r in _ban_rows],
        'weekly_report': ({'week_games': week_games, 'messages': week_messages,  # Beta 139 (500#303)
                          'checkins': week_checkins,
                          'online_now': sum(1 for m in member_rows if m['online']),
                          'goal_progress': min(week_games, goal), 'goal': goal}
                          if is_member else
                          {'week_games': 0, 'messages': 0, 'checkins': 0,
                           'online_now': 0, 'goal_progress': 0, 'goal': 0}),  # Beta 138
    }
    if slim:
        # Ciclo 12 (payload): projecao slim dos campos mortos/
        # duplicados que a tela nao le (conferidos render + patch
        # local um a um; respostas de acao seguem no formato cheio
        # e o patch so atribui). Sem members_limit (aba antiga) o
        # payload segue byte a byte o de sempre.
        _extra['members_stats'] = [
            {key: m[key] for key in (
                'username', 'online', 'wins', 'draws', 'losses',
                'week_games', 'contribution', 'checkins', 'donated')}
            for m in _extra['members_stats']]
        for _event in _extra['events']:
            _event['going_details'] = [
                {'display_name': g['display_name']}
                for g in _event['going_details']]
        _extra['bans'] = [
            {key: b[key] for key in
             ('username', 'display_name', 'active_banner')}
            for b in _extra['bans']]
        _extra['polls'] = [
            {key: poll[key] for key in
             ('id', 'question', 'options', 'votes', 'my_vote',
              'status')}
            for poll in _extra['polls']]
        _extra['tournaments'] = [
            {key: t[key] for key in ('id', 'name', 'standings')}
            for t in _extra['tournaments']]
        _extra['feed'] = [
            {key: f[key] for key in
             ('actor', 'actor_display_name', 'kind')}
            for f in _extra['feed']]
        for _games_key in ('live_games', 'recent_games'):
            _extra[_games_key] = [
                {key: g[key] for key in (
                    'white_user', 'black_user', 'white_display_name',
                    'black_display_name', 'white_banner', 'status',
                    'winner')}
                for g in _extra[_games_key]]
        _extra['war_history'] = [
            {'id': w['id'],
             'opponent': {'id': w['opponent']['id'],
                          'name': w['opponent']['name']},
             'score': w['score'],
             'opponent_score': w['opponent_score']}
            for w in _extra['war_history']]
        for _dead in ('xp_next_level', 'members_total',
                      'members_truncated', 'week_games'):
            _extra.pop(_dead, None)
        # Ciclo 13 (payload, carona): campos mortos do slim que a
        # tela nao le (render+patch conferidos na auditoria;
        # respostas de acao seguem no formato cheio e o patch so
        # atribui, render aceita os dois).
        for _event in _extra['events']:
            for _dead in ('created_by', 'created_by_display_name',
                          'going'):
                _event.pop(_dead, None)
        _war = _extra.get('current_war')
        if _war:
            for _dead in ('created_by', 'created_by_display_name',
                          'duration_hours', 'starts_at',
                          'winner_club_id'):
                _war.pop(_dead, None)
            for _ms in _war.get('member_stats') or []:
                _ms.pop('club_id', None)
            for _wm in _war.get('messages') or []:
                _wm.pop('club_id', None)
                _wm.pop('created_at', None)
    if parts is not None:
        _keys = ((_CLUB_EXTRA_CORE_KEYS if _want_core else ())
                 + (_CLUB_EXTRA_UTILITIES_KEYS if _want_util else ())
                 + (_CLUB_EXTRA_MANAGEMENT_KEYS if _want_mgmt
                    else ()))
        _extra = {key: _extra[key] for key in _keys if key in _extra}
    return _extra


def _club_require(conn, club_id, username, officer=False):
    """(clube, cargo, erro) — guarda comum dos endpoints novos."""
    # Beta 72: id gigante de rota não chega ao bind do banco.
    if not _id_in_range(club_id):
        return None, None, (jsonify({"error": "Clube não encontrado."}), 404)
    club = conn.execute(f"SELECT {_CLUB_ROW_COLUMNS} FROM clubs WHERE id = ?", (club_id,)).fetchone()
    if not club:
        return None, None, (jsonify({"error": "Clube não encontrado."}), 404)
    role = _club_role(conn, club_id, username)
    if not role:
        return club, None, (jsonify({"error": "Você precisa ser membro do clube."}), 403)
    if officer and not _club_is_officer(role):
        return club, role, (jsonify({"error": "Somente líder, vice-líder ou colíder pode fazer isso."}), 403)
    return club, role, None


@social_bp.route('/clubs/ranking', methods=['GET'])
@rate_limit(max_requests=CLUB_RANKING_RATE_LIMIT, window_seconds=SOCIAL_RATE_WINDOW_SECONDS)
def clubs_ranking():
    """Ranking de clubes por troféus, XP e tamanho. Acesso: logado (guarda global)."""
    with get_db() as conn:
        rows = conn.execute(f"""
            SELECT clubs.id, clubs.name, clubs.badge_id, clubs.tag, COALESCE(CAST(clubs.member_count AS INTEGER), 0) AS member_count,
                   COALESCE(clubs.xp, 0) AS xp, COALESCE(clubs.trophies, 0) AS trophies, clubs.leader,
                   lu.display_name AS leader_display, lu.active_banner AS leader_banner
            FROM clubs LEFT JOIN users lu ON CAST(lu.username AS TEXT) = CAST(clubs.leader AS TEXT)
            ORDER BY COALESCE(CAST(clubs.trophies AS INTEGER), 0) DESC, COALESCE(CAST(clubs.xp AS INTEGER), 0) DESC,  -- Beta 87 (B5)
                   COALESCE(CAST(clubs.member_count AS INTEGER), 0) DESC, clubs.id ASC LIMIT {CLUB_RANKING_LIMIT}
        """).fetchall()  # Beta 88: member_count com CAST (comentário fora do SQL)
    return jsonify({"success": True, "clubs": [{
        'id': r['id'], 'name': _as_text(r['name']), 'badge_id': _safe_int(r['badge_id'], CLUB_BADGE_ID_DEFAULT), 'tag': _as_text(r['tag']),  # Beta 91/94
        'member_count': _safe_int(r['member_count'], 0), 'xp': _safe_int(r['xp'], 0), 'level': _club_level(r['xp']),  # Beta 80/88
        'trophies': _safe_int(r['trophies'], 0), 'division': _club_division(r['trophies']),  # Beta 80
        'leader': _as_text(r['leader']),  # Beta 94
        'leader_display_name': _as_text(r['leader_display']) or _as_text(r['leader']),  # Beta 294
        'leader_banner': _as_text(r['leader_banner']),  # Beta 294
        'points': _safe_int(r['trophies'], 0) * CLUB_RANKING_POINTS_PER_TROPHY + _safe_int(r['xp'], 0) // CLUB_RANKING_XP_PER_POINT + _safe_int(r['member_count'], 0),  # Beta 80
    } for r in rows]})


@social_bp.route('/clubs/<int:club_id>/settings', methods=['POST'])
@rate_limit(max_requests=CLUB_MANAGE_RATE_LIMIT, window_seconds=SOCIAL_RATE_WINDOW_SECONDS)
def clubs_settings(club_id):
    """Editar o clube (liderança): textos, brasão, privacidade e limites. Acesso: lideranca do clube; notas internas e regras de entrada so lider ou vice."""
    data = _json_dict(request.get_json(silent=True))  # Beta 96: corpo nao-objeto nao e 500
    username = session.get('username') or ''
    if not username:
        return jsonify({"error": "Não autenticado."}), 401
    with get_db() as conn:
        conn.execute("BEGIN IMMEDIATE")
        club, role, error = _club_require(conn, club_id, username, officer=True)
        if error:
            return error
        # Beta 131 (500#279): campo desconhecido (typo) junto de
        # valido era ignorado com sucesso falso — rejeita antes de
        # gravar qualquer coisa, espelhando /profile/settings
        # (Beta 128). Whitelist = tudo que o cliente atual manda
        # (saveClubSettings) + 'password'.
        if set(data) - {'description', 'announcement',
                        'welcome_message', 'rules', 'slogan', 'tag',
                        'officer_notes', 'watchlist', 'badge_id',
                        'privacy', 'password', 'min_rating',
                        'max_members', 'weekly_goal', 'recruiting_open',
                        'accent', 'featured_member'}:
            return jsonify({"error": "Configuração inválida."}), 400
        updates, params = [], []
        text_fields = {
            'description': CLUB_DESCRIPTION_MAX_CHARS,
            'announcement': CLUB_ANNOUNCEMENT_MAX_CHARS,
            'welcome_message': CLUB_WELCOME_MESSAGE_MAX_CHARS,
            'rules': CLUB_RULES_MAX_CHARS, 'slogan': CLUB_SLOGAN_MAX_CHARS,
            'tag': CLUB_TAG_MAX_CHARS,
            'officer_notes': CLUB_OFFICER_NOTES_MAX_CHARS,
            'watchlist': CLUB_WATCHLIST_MAX_CHARS,
        }
        for field, limit in text_fields.items():
            if field in data:
                # Beta 98: texto não-texto é recusado antes de qualquer escrita.
                if not isinstance(data.get(field), str):
                    return jsonify({"error": "Texto inválido."}), 400
                value = unicodedata.normalize(
                    'NFC', _text_field(data.get(field)).strip())
                # Beta 131 (500#279): texto acima do limite e 400 sem
                # gravar nada (antes truncava em silencio e o resto
                # salvava). Reenviar o valor ja gravado (legado acima
                # do limite, como o cliente faz) nao quebra o salvar.
                if len(value) > limit and value != unicodedata.normalize(
                        'NFC', _as_text(club[field]).strip()):
                    return jsonify({"error": "Texto inválido."}), 400
                # Ciclo 11 (P3): texto exibido do clube sem bidi/Cf;
                # reenviar o valor atual (legado) nao quebra o salvar.
                if _message_has_unsafe_chars(value) and \
                        value != unicodedata.normalize(
                            'NFC', _as_text(club[field]).strip()):
                    return jsonify({"error": "Texto inválido."}), 400
                # Beta 161 (500#277): notas/lista de observação são
                # internas da liderança — colíder lê (oficial), mas
                # apagar/reescrever é só líder/vice. Comparação
                # normalizada: reenviar o texto atual passa.
                if field in CLUB_SENIOR_ONLY_TEXT_SETTINGS and \
                        role not in ('leader', 'vice') and \
                        value != unicodedata.normalize(
                            'NFC', _as_text(club[field]).strip()):
                    return jsonify({"error": "Somente líder ou vice-líder muda as notas internas e as regras de entrada do clube."}), 403
                if field == 'tag' and value and \
                        value != unicodedata.normalize('NFC', _as_text(club['tag'])):
                    # Beta 120: tag é identidade curta do clube — sem
                    # invisível/zalgo, sem homóglifo de reservado e sem
                    # colidir (esqueleto) com a tag de outro clube.
                    # Reenviar a tag atual (cliente faz isso) não é
                    # mudança e não cai na regra nova.
                    # Ciclo 12: 'SUP' so e abreviatura de suporte na
                    # tag (username/display 'sup' seguem livres) —
                    # extra do chamador, com leet/digito (SUP1 cai).
                    if name_has_unsafe_chars(value) or \
                            is_reserved_name(value, ('sup',)):
                        return jsonify({"error": "Tag inválida."}), 400
                    # Ciclo 11 (latencia): candidatos pelo indice +
                    # fallback NULL, predicado original reverificado.
                    if any(confusable_skeleton(_as_text(r['tag'])) ==
                           confusable_skeleton(value)
                           for r in conn.execute(
                               "SELECT tag FROM clubs WHERE id != ? "
                               "AND COALESCE(CAST(tag AS TEXT), '') != '' "
                               "AND (tag_skeleton = ? "
                               "OR tag_skeleton IS NULL)",
                               (club_id, confusable_skeleton(value)))):
                        return jsonify({"error": "Já existe um clube com essa tag."}), 409
                updates.append(f"{field} = ?")
                params.append(value)
                if field == 'tag':
                    # Ciclo 11: tag_skeleton acompanha TODA gravacao
                    # de tag (inclusive reenvio da atual, limpar p/
                    # '' e tag legada em BLOB reenviada como texto)
                    # — cura NULL/stale sem mudar a resposta. Fora
                    # do _changed_fields (abaixo): nao e campo que
                    # o cliente mandou.
                    updates.append("tag_skeleton = ?")
                    params.append(confusable_skeleton(value))
        if 'badge_id' in data:
            badge_id = parse_bounded_integer(data.get('badge_id'), CLUB_BADGE_ID_MIN, CLUB_BADGE_ID_MAX)
            if badge_id is None:
                return jsonify({"error": "Brasão inválido."}), 400
            updates.append("badge_id = ?"); params.append(badge_id)
        # Beta 72: mudar privacidade/senha é só líder/vice (colíder mantém o
        # resto das settings; reenviar a privacidade atual, como o cliente
        # faz, não conta como mudança). private_password sem hash exige
        # senha nova (8+ desde a Beta 289, 500#224) — sem isso o clube travava sem ninguém entrar.
        password_value = data.get('password')
        if 'password' in data and password_value is not None and not isinstance(password_value, str):
            return jsonify({"error": "Senha do clube inválida."}), 400  # Beta 117: [] era ignorado
        if isinstance(password_value, str):
            password_value = password_value.strip()  # Beta 95: create/join fazem strip; settings não fazia e a senha nunca casava
        if 'privacy' in data or password_value:
            if 'privacy' in data and data.get('privacy') not in (
                    'public', 'private_password', 'private_approval'):
                return jsonify({"error": "Privacidade inválida."}), 400
            # Beta 108 (300#106): privacidade gravada em BLOB comparava
            # crua — colíder reenviando a privacidade ATUAL (como o
            # cliente faz) levava 403 de "só líder/vice muda", porque
            # 'public' != b'public'. Compara sempre decodificado.
            current_privacy = _as_text(club['privacy'])
            new_privacy = data.get('privacy', current_privacy)
            if (new_privacy != current_privacy or password_value) and \
                    role not in ('leader', 'vice'):
                return jsonify({"error": "Somente líder ou vice-líder muda a privacidade ou a senha."}), 403
            if password_value:
                if not isinstance(password_value, str) or not (CLUB_PASSWORD_NEW_MIN_CHARS <= len(password_value) <= CLUB_PASSWORD_MAX_CHARS):
                    # Beta 289 (500#224): idem criar (8+ so p/ senha nova).
                    return jsonify({"error": "Dados inválidos.",
                                    "error_code": "club_password_length",
                                    "min_length": CLUB_PASSWORD_NEW_MIN_CHARS,
                                    "max_length": CLUB_PASSWORD_MAX_CHARS}), 400
                updates.append("password_hash = ?")
                params.append(generate_password_hash(password_value, method=PASSWORD_HASH_METHOD))
            elif new_privacy == 'private_password' and not club['password_hash']:
                # Beta 289 (500#224): sem hash, a senha que vier e nova
                # (8+); mensagem traduzida + limites estruturados.
                return jsonify({"error": "Dados inválidos.",
                                "error_code": "club_password_length",
                                "min_length": CLUB_PASSWORD_NEW_MIN_CHARS,
                                "max_length": CLUB_PASSWORD_MAX_CHARS}), 400
            elif ('privacy' in data and data.get('privacy') == 'private_password'
                    and _as_text(club['privacy']) != 'private_password'):
                # Beta 106 (300#80): voltar a private_password sem senha nova
                # reativava o hash antigo em silêncio — quem achava que a
                # senha anterior tinha morrido ao virar público se enganava
                # (e quem a conhecia voltava a entrar). Troca de privacidade
                # PARA senha exige senha nova; reenviar a privacidade atual,
                # como o cliente faz, segue sem senha (nada muda).
                return jsonify({"error": "Dados inválidos.",
                                "error_code": "club_password_length",
                                "min_length": CLUB_PASSWORD_NEW_MIN_CHARS,
                                "max_length": CLUB_PASSWORD_MAX_CHARS}), 400
            if 'privacy' in data:
                updates.append("privacy = ?"); params.append(data['privacy'])
        if 'min_rating' in data:
            value = parse_bounded_integer(data.get('min_rating'), 0, CLUB_ENTRY_MIN_RATING_MAX)
            if value is None:
                return jsonify({"error": "Rating mínimo inválido."}), 400
            # Beta 161 (500#277): rating mínimo é regra de entrada
            # (estrutural) — colíder só reenvia o atual.
            if role not in ('leader', 'vice') and \
                    value != _safe_int(club['min_rating'], 0):
                return jsonify({"error": "Somente líder ou vice-líder muda as notas internas e as regras de entrada do clube."}), 403
            updates.append("min_rating = ?"); params.append(value)
        if 'max_members' in data:
            # Beta 97: settings só mantém/reduz o teto já comprado; aumentar
            # vagas é pelo upgrade do cofre (+10 por 500). Antes dava para
            # gravar 5000 vagas grátis e anular o upgrade pago.
            value = parse_bounded_integer(data.get('max_members'),
                                          CLUB_MIN_MAX_MEMBERS,
                                          CLUB_MAX_MEMBERS_SANE_CAP)
            real_count = conn.execute(
                "SELECT COUNT(*) AS n FROM club_members WHERE club_id = ?",
                (club_id,)).fetchone()['n']
            current_cap = _safe_int(club['max_members'], CLUB_DEFAULT_MAX_MEMBERS); current_cap = current_cap if current_cap >= CLUB_MIN_MAX_MEMBERS else CLUB_DEFAULT_MAX_MEMBERS  # Beta 129 (500#291)
            if value is None or value < real_count or value > current_cap:
                return jsonify({"error": "Limite de membros inválido. Aumente vagas pelo cofre do clube."}), 400
            # Beta 161 (500#277): reduzir o teto de membros é
            # estrutural (pode travar entradas) — só líder/vice;
            # colíder reenviando o teto atual passa.
            if role not in ('leader', 'vice') and value != current_cap:
                return jsonify({"error": "Somente líder ou vice-líder muda as notas internas e as regras de entrada do clube."}), 403
            updates.append("max_members = ?"); params.append(value)
        if 'weekly_goal' in data:
            value = parse_bounded_integer(data.get('weekly_goal'),
                                          CLUB_WEEKLY_GOAL_MIN,
                                          CLUB_WEEKLY_GOAL_MAX)
            if value is None:
                return jsonify({"error": "Meta semanal inválida."}), 400
            # Beta 140 (500#298): rebaixar a meta para valor JA
            # alcancado pelos jogos desta semana, com resgate ainda
            # disponivel, fabricava o premio retroativo — 400.
            # Rebaixar para valor ainda nao atingido segue livre;
            # meta ja resgatada nesta semana tambem (nada a fabricar);
            # reenviar/manter/aumentar nao e rebaixamento.
            _current_goal = max(CLUB_WEEKLY_GOAL_MIN,
                                _safe_int(club['weekly_goal'],
                                          CLUB_WEEKLY_GOAL_DEFAULT))
            if value < _current_goal and \
                    _as_text(club['goal_claimed_week']) != \
                    _club_week_key(_utcnow_naive()) and \
                    value <= _club_week_games(conn, club_id):
                return jsonify({"error": "A meta semanal não pode ser reduzida para um valor já alcançado nesta semana."}), 400
            updates.append("weekly_goal = ?"); params.append(value)
        if 'recruiting_open' in data:
            # Beta 72: só bool de verdade (1/"false" não viram verdade).
            if not isinstance(data.get('recruiting_open'), bool):
                return jsonify({"error": "Recrutamento inválido."}), 400
            # Beta 161 (500#277): abrir/fechar o recrutamento é
            # regra de entrada — só líder/vice; reenviar o estado
            # atual (saneado como no payload) passa.
            if role not in ('leader', 'vice') and \
                    data['recruiting_open'] != bool(
                        _safe_int(club['recruiting_open'], 0)):
                return jsonify({"error": "Somente líder ou vice-líder muda as notas internas e as regras de entrada do clube."}), 403
            updates.append("recruiting_open = ?")
            params.append(1 if data['recruiting_open'] else 0)
        if 'accent' in data:
            if data.get('accent') not in ('amber', 'emerald', 'blue', 'rose', 'violet'):
                return jsonify({"error": "Cor inválida."}), 400
            updates.append("accent = ?"); params.append(data['accent'])
        if 'featured_member' in data:
            # Tipo errado é 400 como nos demais campos — antes dict/lista
            # viravam '' e limpavam o destaque em silêncio.
            if not isinstance(data.get('featured_member'), str):
                return jsonify({"error": "Texto inválido."}), 400
            featured = _text_field(data.get('featured_member') or '').strip()
            # Beta 72: destaque obsoleto reenviado pelo cliente (igual ao
            # gravado, mas já saiu) não quebra salvar o resto.
            # Beta 108 (300#106): destaque gravado em BLOB nunca casava
            # com o reenviado e o salvar inteiro levava 400.
            featured = _canonical_username(conn, featured) if featured else featured  # Beta 133: caixa diferente resolve
            if featured and featured != _as_text(club['featured_member']):
                if not _club_role(conn, club_id, featured):
                    return jsonify({"error": "Membro destaque precisa ser do clube."}), 400
                updates.append("featured_member = ?"); params.append(featured)
            elif not featured:
                updates.append("featured_member = ?"); params.append('')
        if not updates:
            return jsonify({"error": "Nada para atualizar."}), 400
        # Beta 140 (500#286): detail do evento settings = NOMES dos
        # campos que mudaram de verdade (o cliente reenvia tudo;
        # reenvio igual nao entra), nunca valores - senha/segredo
        # jamais vai ao historico, so o nome 'password'.
        _changed_fields = []
        for _assignment, _new_value in zip(updates, params):
            _column = _assignment.split(' =')[0]
            if _column == 'tag_skeleton':
                continue  # Ciclo 11: derivado, nao entra no evento
            if _column == 'password_hash':
                _changed_fields.append('password')
                continue
            _old_value = club[_column]
            if isinstance(_new_value, int):
                _same = _safe_int(_old_value, -1) == _new_value
            else:
                _same = unicodedata.normalize(
                    'NFC', _as_text(_old_value).strip()) == \
                    unicodedata.normalize('NFC', _as_text(_new_value).strip())
            if not _same:
                _changed_fields.append(_column)
        conn.execute(f"UPDATE clubs SET {', '.join(updates)} WHERE id = ?", (*params, club_id))
        _club_event(conn, club_id, username, 'settings',
                    ','.join(_changed_fields))
        # Ciclo 3 (Fase C): eco do que ficou gravado (sem senha) p/
        # a tela aplicar local; destaque com nome/capa atuais.
        _saved = conn.execute(
            f"SELECT {_CLUB_ROW_COLUMNS} FROM clubs WHERE id = ?",
            (club_id,)).fetchone()
        _feat_ids = player_identities(conn, [_saved['featured_member']])
        _settings = {
            'description': _as_text(_saved['description']),
            'announcement': _as_text(_saved['announcement']),
            'welcome_message': _as_text(_saved['welcome_message']),
            'rules': _as_text(_saved['rules']),
            'slogan': _as_text(_saved['slogan']),
            'tag': _as_text(_saved['tag']),
            'badge_id': _safe_int(_saved['badge_id'],
                                  CLUB_BADGE_ID_DEFAULT),
            'privacy': _as_text(_saved['privacy']),
            'min_rating': _safe_int(_saved['min_rating'], 0),
            'max_members': _club_action_state(
                conn, club_id).get('max_members'),
            'weekly_goal': max(
                CLUB_WEEKLY_GOAL_MIN,
                _safe_int(_saved['weekly_goal'],
                          CLUB_WEEKLY_GOAL_DEFAULT)),
            'recruiting_open': bool(
                _safe_int(_saved['recruiting_open'], 0)),
            'accent': _as_text(_saved['accent']) or 'amber',
            'featured_member': _as_text(_saved['featured_member']),
            'featured_display_name': display_name_of(
                _feat_ids, _saved['featured_member']),
            'featured_banner': banner_of(
                _feat_ids, _saved['featured_member']),
            'officer_notes': _as_text(_saved['officer_notes']),
            'watchlist': _as_text(_saved['watchlist']),
        }
    return jsonify({"success": True, "settings": _settings})


@social_bp.route('/clubs/<int:club_id>/members/role', methods=['POST'])
@rate_limit(max_requests=CLUB_MANAGE_RATE_LIMIT, window_seconds=SOCIAL_RATE_WINDOW_SECONDS)
def clubs_member_role(club_id):
    """Promover/rebaixar: ninguém mexe em cargo igual ou maior que o seu. Acesso: lideranca do clube, mexendo so em cargo menor que o proprio."""
    data = _json_dict(request.get_json(silent=True))  # Beta 96: corpo nao-objeto nao e 500
    username = session.get('username') or ''
    target = _text_field(data.get('username') or '').strip()
    new_role = _text_field(data.get('role') or '')
    if not username or not target or new_role not in ('vice', 'coleader', 'member'):
        return jsonify({"error": "Dados inválidos."}), 400
    with get_db() as conn:
        conn.execute("BEGIN IMMEDIATE")
        club, role, error = _club_require(conn, club_id, username, officer=True)
        if error:
            return error
        target = _canonical_username(conn, target)  # Beta 133: alvo com caixa diferente
        target_role = _club_role(conn, club_id, target)
        if not target_role:
            return jsonify({"error": "Membro não encontrado."}), 404
        if new_role == target_role:
            # Beta 129 (500#281): promocao no-op nao gera evento/spam.
            return jsonify({"success": True, "role": new_role,
                            "username": target})  # Ciclo 3 (Fase C)
        # Beta 87 (B2): .get(...,0) — cargo corrompido do alvo não vira KeyError/500.
        if CLUB_ROLE_RANK[role] <= CLUB_ROLE_RANK.get(target_role, 0) or \
                CLUB_ROLE_RANK[role] <= CLUB_ROLE_RANK[new_role]:
            return jsonify({"error": "Você não pode alterar esse cargo."}), 403
        conn.execute(
            "UPDATE club_members SET role = ? WHERE club_id = ? AND CAST(username AS TEXT) = CAST(? AS TEXT)",
            (new_role, club_id, target))
        _club_event(conn, club_id, username, 'role', f"{target}:{new_role}")
    return jsonify({"success": True, "role": new_role,
                    "username": target})  # Ciclo 3 (Fase C)


@social_bp.route('/clubs/<int:club_id>/members/transfer', methods=['POST'])
@rate_limit(max_requests=CLUB_TRANSFER_RATE_LIMIT, window_seconds=SOCIAL_RATE_WINDOW_SECONDS)
def clubs_transfer_leadership(club_id):
    """Transferir liderança (só o líder; ele vira vice-líder). Acesso: somente o lider, com autenticacao fresca, para um membro do clube."""
    data = _json_dict(request.get_json(silent=True))  # Beta 96: corpo nao-objeto nao e 500
    username = session.get('username') or ''
    target = _text_field(data.get('username') or '').strip()
    if not username or not target or target == username:
        return jsonify({"error": "Dados inválidos."}), 400
    # Beta 140 (500#282, parcial): transferir a lideranca exige
    # autenticacao fresca (<= 600 s), mesmo padrao do reset/delete
    # em blueprints/user.py — sessao restaurada pelo remember-token
    # (sem auth_time), auth_time bool/futuro/ausente nao transfere
    # o clube com cookie vazado. Confirmacao extra segue aberta.
    auth_time = session.get('auth_time')
    if isinstance(auth_time, bool) or not isinstance(auth_time, (int, float)) or not (0 <= time.time() - auth_time <= CLUB_TRANSFER_FRESH_AUTH_SECONDS):
        return jsonify({"error": "Entre de novo com sua conta para transferir a liderança."}), 403
    with get_db() as conn:
        conn.execute("BEGIN IMMEDIATE")
        club, role, error = _club_require(conn, club_id, username)
        if error:
            return error
        if role != 'leader':
            return jsonify({"error": "Somente o líder pode transferir a liderança."}), 403
        target = _canonical_username(conn, target)  # Beta 133
        if target == username:
            return jsonify({"error": "Dados inválidos."}), 400
        # Beta 133 (500#276): transferir p/ membro sem conta deixava o
        # clube com lider fantasma; exige conta real do alvo.
        if not conn.execute(
                "SELECT 1 FROM users WHERE CAST(username AS TEXT) = CAST(? AS TEXT)",
                (target,)).fetchone():
            return jsonify({"error": "Membro não encontrado."}), 404
        if not _club_role(conn, club_id, target):
            return jsonify({"error": "Membro não encontrado."}), 404
        conn.execute("UPDATE clubs SET leader = ? WHERE id = ?", (target, club_id))
        conn.execute("UPDATE club_members SET role = 'vice' WHERE club_id = ? AND CAST(username AS TEXT) = CAST(? AS TEXT)",
                     (club_id, username))
        conn.execute("UPDATE club_members SET role = 'leader' WHERE club_id = ? AND CAST(username AS TEXT) = CAST(? AS TEXT)",
                     (club_id, target))
        _club_event(conn, club_id, username, 'transfer', target)
    return jsonify({"success": True, "leader": target})


@social_bp.route('/clubs/<int:club_id>/members/kick', methods=['POST'])
@rate_limit(max_requests=CLUB_MANAGE_RATE_LIMIT, window_seconds=SOCIAL_RATE_WINDOW_SECONDS)
def clubs_kick(club_id):
    """Expulsar membro de cargo menor (ban=True também impede voltar). Acesso: lideranca do clube, expulsando so cargo menor que o proprio."""
    data = _json_dict(request.get_json(silent=True))  # Beta 96: corpo nao-objeto nao e 500
    username = session.get('username') or ''
    target = _text_field(data.get('username') or '').strip()
    # Beta 135 (500#283): ban presente e nao-booleano ('true', 1) e
    # pedido ambiguo — 400 em vez de expulsar sem banir em silencio.
    if 'ban' in data and not isinstance(data.get('ban'), bool):
        return jsonify({"error": "Dados inválidos."}), 400
    ban = data.get('ban') is True
    if not username or not target or target == username:
        return jsonify({"error": "Dados inválidos."}), 400
    with get_db() as conn:
        conn.execute("BEGIN IMMEDIATE")
        club, role, error = _club_require(conn, club_id, username, officer=True)
        if error:
            return error
        target = _canonical_username(conn, target)  # Beta 133
        if target == username:
            return jsonify({"error": "Dados inválidos."}), 400
        target_role = _club_role(conn, club_id, target)
        if not target_role:
            return jsonify({"error": "Membro não encontrado."}), 404
        if CLUB_ROLE_RANK[role] <= CLUB_ROLE_RANK.get(target_role, 0):
            return jsonify({"error": "Você não pode expulsar esse membro."}), 403
        # Beta 135 (500#283): snapshot do expulso no detail do evento
        # (apelido/checkins/doacoes somem com a linha do membro; a
        # auditoria guarda o que ele tinha ao sair).
        _snapshot = conn.execute(
            "SELECT nickname, checkins, donated FROM club_members "
            "WHERE club_id = ? AND CAST(username AS TEXT) = CAST(? AS TEXT)",
            (club_id, target)).fetchone()
        _kick_detail = target
        if _snapshot:
            _nickname = _as_text(_snapshot['nickname']).replace('|', '/')[:CLUB_KICK_SNAPSHOT_NICKNAME_MAX_CHARS]
            _kick_detail = (f"{target}|nickname={_nickname}"
                            f"|checkins={max(0, _safe_int(_snapshot['checkins']))}"
                            f"|donated={max(0, _safe_int(_snapshot['donated']))}")
        conn.execute("DELETE FROM club_members WHERE club_id = ? AND CAST(username AS TEXT) = CAST(? AS TEXT)",
                     (club_id, target))
        # Beta 106 (300#84): expulso também perde os itens abertos.
        _club_cancel_member_open_items(conn, club_id, target)
        # Beta 72: expulso não continua como destaque do clube.
        conn.execute(
            "UPDATE clubs SET featured_member = '' WHERE id = ? AND CAST(featured_member AS TEXT) = CAST(? AS TEXT)",
            (club_id, target))
        if ban:
            conn.execute(
                "INSERT OR IGNORE INTO club_bans (club_id, username, banned_by) VALUES (?, ?, ?)",
                (club_id, target, username))
        recalc_club_member_count(conn, club_id)  # Beta 137 (300#93)
        _club_event(conn, club_id, username, 'ban' if ban else 'kick', _kick_detail)  # Beta 135 (500#283)
        # Ciclo 3 (Fase C): patch local (remover membro; ban entra
        # na lista de banidos com nome/capa atuais).
        _patch = {"username": target,
                  "member_count": _safe_int(conn.execute(
                      "SELECT member_count FROM clubs WHERE id = ?",
                      (club_id,)).fetchone()['member_count'], 0),
                  # Ciclo 5: records completo (+3 SQL, acao rara) —
                  # expulso nao segue recordista/media velha no patch.
                  "records": _club_records(conn, club_id),
                  "ban": None}
        if ban:
            _ban_ids = player_identities(conn, [target, username])
            _patch["ban"] = {
                'username': target,
                'display_name': display_name_of(_ban_ids, target),
                'active_banner': banner_of(_ban_ids, target),
                'banned_by': username,
                'banned_by_display_name':
                    display_name_of(_ban_ids, username)}
    return jsonify({"success": True, "banned": ban, **_patch})


@social_bp.route('/clubs/<int:club_id>/members/unban', methods=['POST'])
@rate_limit(max_requests=CLUB_MANAGE_RATE_LIMIT, window_seconds=SOCIAL_RATE_WINDOW_SECONDS)
def clubs_unban(club_id):
    """Remove o ban de um jogador do clube. Acesso: lider ou vice-lider do clube."""
    data = _json_dict(request.get_json(silent=True))  # Beta 96: corpo nao-objeto nao e 500
    username = session.get('username') or ''
    target = _text_field(data.get('username') or '').strip()
    if not username or not target:
        return jsonify({"error": "Dados inválidos."}), 400
    with get_db() as conn:
        conn.execute("BEGIN IMMEDIATE")
        club, role, error = _club_require(conn, club_id, username, officer=True)
        if error:
            return error
        # Beta 72: desbanir é poder de líder/vice, não de colíder.
        if role not in ('leader', 'vice'):
            return jsonify({"error": "Somente líder ou vice-líder desbane."}), 403
        target = _canonical_username(conn, target)  # Beta 133
        removed = conn.execute(
            "DELETE FROM club_bans WHERE club_id = ? AND CAST(username AS TEXT) = ?", (club_id, target))
        if removed.rowcount == 0:  # Beta 99 (500#284): duplicado removido é sucesso
            return jsonify({"error": "Jogador não está banido."}), 404
        _club_event(conn, club_id, username, 'unban', target)
    return jsonify({"success": True,
                    "username": target})  # Ciclo 3 (Fase C)


@social_bp.route('/clubs/<int:club_id>/members/mute', methods=['POST'])
@rate_limit(max_requests=CLUB_MANAGE_RATE_LIMIT, window_seconds=SOCIAL_RATE_WINDOW_SECONDS)
def clubs_mute(club_id):
    """Silenciar no chat do clube por algumas horas (0 remove o silêncio). Acesso: lideranca do clube, silenciando so cargo menor que o proprio."""
    import datetime
    data = _json_dict(request.get_json(silent=True))  # Beta 96: corpo nao-objeto nao e 500
    username = session.get('username') or ''
    target = _text_field(data.get('username') or '').strip()
    hours = parse_bounded_integer(data.get('hours', CLUB_MUTE_DEFAULT_HOURS), 0, CLUB_MUTE_MAX_HOURS)
    if not username or not target or hours is None:
        return jsonify({"error": "Dados inválidos."}), 400
    with get_db() as conn:
        conn.execute("BEGIN IMMEDIATE")
        club, role, error = _club_require(conn, club_id, username, officer=True)
        if error:
            return error
        target = _canonical_username(conn, target)  # Beta 133
        target_role = _club_role(conn, club_id, target)
        if not target_role:
            return jsonify({"error": "Membro não encontrado."}), 404  # Beta 129 (500#285)
        if CLUB_ROLE_RANK[role] <= CLUB_ROLE_RANK.get(target_role, 0):
            return jsonify({"error": "Você não pode silenciar esse membro."}), 403
        until = (_utcnow_naive() + datetime.timedelta(hours=hours)).strftime(
            '%Y-%m-%d %H:%M:%S') if hours else None
        conn.execute(
            "UPDATE club_members SET muted_until = ? WHERE club_id = ? AND CAST(username AS TEXT) = CAST(? AS TEXT)",
            (until, club_id, target))
        _club_event(conn, club_id, username, 'mute', target)
    return jsonify({"success": True, "muted_until": until,
                    "username": target})  # Ciclo 3 (Fase C)


@social_bp.route('/clubs/<int:club_id>/members/profile', methods=['POST'])
@rate_limit(max_requests=CLUB_MANAGE_RATE_LIMIT, window_seconds=SOCIAL_RATE_WINDOW_SECONDS)
def clubs_member_profile(club_id):
    """Apelido no clube (o próprio ou liderança) e título (liderança). Acesso: membro do clube; editar outro membro ou titulo so a lideranca."""
    data = _json_dict(request.get_json(silent=True))  # Beta 96: corpo nao-objeto nao e 500
    username = session.get('username') or ''
    target = _text_field(data.get('username') or username).strip()
    if not username or not target:
        return jsonify({"error": "Dados inválidos."}), 400
    with get_db() as conn:
        conn.execute("BEGIN IMMEDIATE")
        club, role, error = _club_require(conn, club_id, username)
        if error:
            return error
        target = _canonical_username(conn, target)  # Beta 133
        if target != username and not _club_is_officer(role):
            return jsonify({"error": "Somente a liderança edita outro membro."}), 403
        target_role = _club_role(conn, club_id, target)
        if not target_role:
            return jsonify({"error": "Membro não encontrado."}), 404
        # Beta 120: apelido/título sem invisível/zalgo e sem homóglifo
        # de reservado nem de outro membro do clube (username, display
        # name ou apelido alheio) — validado ANTES de qualquer escrita.
        # Apelido também não imita cargo ('líder', 'admin'...); título
        # é concedido pela liderança, então cargo nele é legítimo.
        _other_skeletons = set()
        for _r in conn.execute(
                "SELECT cm.username, cm.nickname, u.display_name "
                "FROM club_members cm JOIN users u "
                "ON CAST(u.username AS TEXT) = CAST(cm.username AS TEXT) "
                "WHERE cm.club_id = ? AND CAST(cm.username AS TEXT) != CAST(? AS TEXT)",
                (club_id, target)):
            for _field in ('username', 'nickname', 'display_name'):
                if _as_text(_r[_field]):
                    _other_skeletons.add(confusable_skeleton(_as_text(_r[_field])))
        _current_member = conn.execute(
            "SELECT nickname, title FROM club_members WHERE club_id = ? "
            "AND CAST(username AS TEXT) = CAST(? AS TEXT)",
            (club_id, target)).fetchone()
        for _field, _label, _authority in (
                ('nickname', 'Apelido', True), ('title', 'Título', False)):
            if _field in data and isinstance(data.get(_field), str):
                _value = unicodedata.normalize(
                    'NFC', _text_field(data.get(_field)).strip()[:CLUB_MEMBER_PROFILE_TEXT_MAX_CHARS])
                # Reenviar o valor atual não é mudança (legado não trava).
                if _current_member and _value == unicodedata.normalize(
                        'NFC', _as_text(_current_member[_field])):
                    continue
                if _value and (name_has_unsafe_chars(_value)
                               or is_reserved_name(_value)
                               or confusable_skeleton(_value) in _other_skeletons
                               or (_authority and confusable_skeleton(_value) in {
                                   'lider', 'líder', 'leader', 'vice',
                                   'coleader', 'colíder', 'moderador', 'mod',
                                   'dono', 'owner', 'oficial', 'officer'})):
                    return jsonify({"error": f"{_label} inválido."}), 400
        # Beta 72: validar o título ANTES de gravar o apelido (sem escrita
        # parcial em erro) e respeitar a hierarquia do alvo — oficial não
        # altera título de cargo maior/igual, exceto o próprio.
        if 'title' in data:
            # Beta 98 (conf. 3): o tipo do título é conferido AQUI, antes de
            # gravar o apelido — recusar depois gravava o apelido e devolvia
            # erro (escrita parcial commitada pelo fim normal do `with`).
            if not isinstance(data.get('title'), str):
                return jsonify({"error": "Título inválido."}), 400
            if not _club_is_officer(role):
                return jsonify({"error": "Somente a liderança define títulos."}), 403
            if target != username and \
                    CLUB_ROLE_RANK.get(role, 0) <= CLUB_ROLE_RANK.get(target_role, 0):
                return jsonify({"error": "Você não pode alterar o título desse membro."}), 403
        if 'nickname' in data:
            # Beta 79: mesma hierarquia do título — oficial não edita o
            # apelido de membro de cargo maior/igual (exceto o próprio).
            if target != username and \
                    CLUB_ROLE_RANK.get(role, 0) <= CLUB_ROLE_RANK.get(target_role, 0):
                return jsonify({"error": "Você não pode alterar o apelido desse membro."}), 403
            # Beta 98: apelido não-texto é recusado (não apaga nem grava repr).
            if not isinstance(data.get('nickname'), str):
                return jsonify({"error": "Apelido inválido."}), 400
            _new_nickname = unicodedata.normalize(
                'NFC', _text_field(data.get('nickname')).strip()[:CLUB_MEMBER_PROFILE_TEXT_MAX_CHARS])
            conn.execute(
                "UPDATE club_members SET nickname = ? WHERE club_id = ? AND CAST(username AS TEXT) = CAST(? AS TEXT)",
                (_new_nickname, club_id, target))
            # Beta 140 (500#286): auditoria anti-impersonacao — evento
            # member_profile com detail alvo:campo=valor, so se mudar
            # de verdade (reenvio igual nao gera evento).
            if _new_nickname != unicodedata.normalize(
                    'NFC', _as_text(_current_member['nickname'])
                    if _current_member else ''):
                _club_event(conn, club_id, username, 'member_profile',
                            f"{target}:nickname={_new_nickname}")
        if 'title' in data:
            # Beta 98: título não-texto é recusado (mesma regra do apelido).
            if not isinstance(data.get('title'), str):
                return jsonify({"error": "Título inválido."}), 400
            _new_title = unicodedata.normalize(
                'NFC', _text_field(data.get('title')).strip()[:CLUB_MEMBER_PROFILE_TEXT_MAX_CHARS])
            conn.execute(
                "UPDATE club_members SET title = ? WHERE club_id = ? AND CAST(username AS TEXT) = CAST(? AS TEXT)",
                (_new_title, club_id, target))
            # Beta 140 (500#286): idem apelido, para o titulo.
            if _new_title != unicodedata.normalize(
                    'NFC', _as_text(_current_member['title'])
                    if _current_member else ''):
                _club_event(conn, club_id, username, 'member_profile',
                            f"{target}:title={_new_title}")
        # Ciclo 3 (Fase C): valores finais p/ patch local.
        _final_member = conn.execute(
            "SELECT nickname, title FROM club_members WHERE club_id = ? "
            "AND CAST(username AS TEXT) = CAST(? AS TEXT)",
            (club_id, target)).fetchone()
    return jsonify({"success": True, "username": target,
                    "nickname": _as_text(_final_member['nickname'])
                    if _final_member else '',
                    "title": _as_text(_final_member['title'])
                    if _final_member else ''})


@social_bp.route('/clubs/<int:club_id>/pin', methods=['POST'])
@rate_limit(max_requests=CLUB_CHAT_PIN_RATE_LIMIT, window_seconds=SOCIAL_RATE_WINDOW_SECONDS)
def clubs_pin_message(club_id):
    """Fixa ou desfixa a mensagem destacada do clube. Acesso: lideranca do clube (lider, vice ou
    colider).
    """
    data = _json_dict(request.get_json(silent=True))  # Beta 96: corpo nao-objeto nao e 500
    username = session.get('username') or ''
    # Beta 72: message_id inválido retorna 400 em vez de desfixar em
    # silêncio; desfixar de propósito é message_id explicitamente nulo.
    if data.get('message_id') is None and 'message_id' in data:
        message_id = None
    else:
        message_id = parse_bounded_integer(data.get('message_id'), 1, 2_147_483_647)
        if message_id is None:
            return jsonify({"error": "Mensagem inválida."}), 400
    with get_db() as conn:
        conn.execute("BEGIN IMMEDIATE")
        club, role, error = _club_require(conn, club_id, username, officer=True)
        if error:
            return error
        if message_id is not None and not conn.execute(
                "SELECT 1 FROM club_messages WHERE id = ? AND club_id = ?",
                (message_id, club_id)).fetchone():
            return jsonify({"error": "Mensagem não encontrada."}), 404
        conn.execute("UPDATE clubs SET pinned_message_id = ? WHERE id = ?",
                     (message_id, club_id))
        _club_event(conn, club_id, username, 'pin')
        # Ciclo 3 (Fase C): fixada montada p/ patch local.
        _pinned = _club_pinned_dict(conn, club_id, message_id)
    return jsonify({"success": True, "pinned_message_id": message_id,
                    "pinned_message": _pinned})


@social_bp.route('/clubs/<int:club_id>/messages/<int:message_id>/like', methods=['POST'])
@rate_limit(max_requests=CLUB_CHAT_LIKE_RATE_LIMIT, window_seconds=SOCIAL_RATE_WINDOW_SECONDS)
def clubs_like_message(club_id, message_id):
    """Curte ou descurte mensagem do chat do clube. Acesso: membro nao silenciado, nunca na propria
    mensagem.
    """
    username = session.get('username') or ''
    if not username:
        return jsonify({"error": "Não autenticado."}), 401
    if not _id_in_range(message_id):
        return jsonify({"error": "Mensagem não encontrada."}), 404
    with get_db() as conn:
        conn.execute("BEGIN IMMEDIATE")  # Beta 72: trava como os demais POSTs
        club, role, error = _club_require(conn, club_id, username)
        if error:
            return error
        _msg = conn.execute(
                "SELECT sender FROM club_messages WHERE id = ? AND club_id = ?",
                (message_id, club_id)).fetchone()
        if not _msg:
            return jsonify({"error": "Mensagem não encontrada."}), 404
        # Ciclo 13: mensagem de bloqueado nem aparece p/ quem
        # bloqueou — curtir responde como inexistente (descurtir
        # legado idem: a reacao antiga fica, sem canal novo).
        if conn.execute(
                "SELECT 1 FROM user_blocks WHERE "
                "CAST(blocker AS TEXT) = CAST(? AS TEXT) AND "
                "CAST(blocked AS TEXT) = CAST(? AS TEXT)",
                (username, _as_text(_msg['sender']))).fetchone():
            return jsonify({"error": "Mensagem não encontrada."}), 404
        # Beta 117: membro silenciado nao interage (nem curtindo).
        _member = conn.execute(
            "SELECT muted_until FROM club_members WHERE club_id = ? AND CAST(username AS TEXT) = CAST(? AS TEXT)",
            (club_id, username)).fetchone()
        if _member and _club_is_muted(_member):
            return jsonify({"error": "Você está silenciado neste clube."}), 403
        # Beta 124: reacao previa em BLOB nao colidia com a PK e o
        # primeiro clique contava 2 em vez de descurtir.
        already = conn.execute(
            "SELECT 1 FROM club_message_reactions WHERE message_id = ? "
            "AND CAST(username AS TEXT) = CAST(? AS TEXT)",
            (message_id, username)).fetchone()
        if already:
            conn.execute(
                "DELETE FROM club_message_reactions WHERE message_id = ? AND CAST(username AS TEXT) = CAST(? AS TEXT)",
                (message_id, username))
            liked = False
        elif _as_text(_msg['sender']) == username:
            # Beta 129 (500#288): nao curte a propria (descurtir legado ok).
            return jsonify({"error": "Você não pode curtir a própria mensagem."}), 403
        else:
            conn.execute(
                "INSERT INTO club_message_reactions (message_id, username) VALUES (?, ?)",
                (message_id, username))
            liked = True
        likes = conn.execute(
            "SELECT COUNT(DISTINCT CAST(username AS TEXT)) AS n FROM club_message_reactions WHERE message_id = ?",
            (message_id,)).fetchone()['n']
    return jsonify({"success": True, "likes": likes, "liked": liked,
                    "message_id": message_id})  # Ciclo 3 (Fase C)


@social_bp.route('/clubs/<int:club_id>/messages/<int:message_id>/delete', methods=['POST'])
@rate_limit(max_requests=CLUB_CHAT_DELETE_RATE_LIMIT, window_seconds=SOCIAL_RATE_WINDOW_SECONDS)
def clubs_delete_message(club_id, message_id):
    """Apaga mensagem do chat do clube. Acesso: autor da mensagem, ou lideranca de cargo maior que
    o do autor.
    """
    username = session.get('username') or ''
    if not username:
        return jsonify({"error": "Não autenticado."}), 401
    if not _id_in_range(message_id):
        return jsonify({"error": "Mensagem não encontrada."}), 404
    with get_db() as conn:
        conn.execute("BEGIN IMMEDIATE")
        club, role, error = _club_require(conn, club_id, username)
        if error:
            return error
        message = conn.execute(
            "SELECT sender, content FROM club_messages WHERE id = ? AND club_id = ?",
            (message_id, club_id)).fetchone()
        if not message:
            return jsonify({"error": "Mensagem não encontrada."}), 404
        # Beta 108 (300#107): sender em BLOB nunca casava com o autor —
        # ele levava 403 ao apagar a PRÓPRIA mensagem (e oficial de
        # cargo menor passava pelo ramo da hierarquia). Decodifica.
        if _as_text(message['sender']) != username:
            # Beta 100: hierarquia como mute/kick — oficial só apaga de cargo
            # menor (colíder não apaga mensagem do líder/vice).
            if not _club_is_officer(role):
                return jsonify({"error": "Somente o autor ou a liderança apaga a mensagem."}), 403
            _author_role = _club_role(conn, club_id, _as_text(message['sender']))
            if CLUB_ROLE_RANK.get(role, 0) <= CLUB_ROLE_RANK.get(_author_role or 'member', 0):
                return jsonify({"error": "Você só pode apagar mensagens de membros de cargo menor."}), 403
        conn.execute("DELETE FROM club_messages WHERE id = ?", (message_id,))
        conn.execute("DELETE FROM club_message_reactions WHERE message_id = ?", (message_id,))
        conn.execute(
            "UPDATE clubs SET pinned_message_id = NULL WHERE id = ? AND pinned_message_id = ?",
            (club_id, message_id))
        # Beta 135 (500#287): auditoria com autor + hash/tamanho do
        # conteudo apagado — prova o que saiu sem guardar o texto.
        _deleted_content = _as_text(message['content'])
        _club_event(conn, club_id, username, 'delete_message',
                    f"{_as_text(message['sender'])}|sha256="
                    f"{hashlib.sha256(_deleted_content.encode('utf-8', 'replace')).hexdigest()[:CLUB_MESSAGE_DELETE_AUDIT_HASH_CHARS]}"
                    f"|len={len(_deleted_content)}")
    return jsonify({"success": True,
                    "message_id": message_id})  # Ciclo 3 (Fase C)


@social_bp.route('/clubs/<int:club_id>/invite-code/rotate', methods=['POST'])
@rate_limit(max_requests=CLUB_INVITE_CODE_ROTATE_RATE_LIMIT, window_seconds=SOCIAL_RATE_WINDOW_SECONDS)
def clubs_rotate_invite_code(club_id):
    """Gera novo codigo de convite do clube e reinicia validade e usos. Acesso: lider ou vice-lider
    do clube.
    """
    username = session.get('username') or ''
    if not username:
        return jsonify({"error": "Não autenticado."}), 401
    with get_db() as conn:
        conn.execute("BEGIN IMMEDIATE")
        club, role, error = _club_require(conn, club_id, username, officer=True)
        if error:
            return error
        # Beta 72: girar o código de convite é só líder/vice.
        if role not in ('leader', 'vice'):
            return jsonify({"error": "Somente líder ou vice-líder troca o código de convite."}), 403
        code = _club_new_invite_code(conn)
        # Beta 160 (500#225): girar recomeca validade e contador.
        _now = _utcnow_naive()
        conn.execute(
            "UPDATE clubs SET invite_code = ?, invite_code_created_at = ?, "
            "invite_code_uses = 0 WHERE id = ?",
            (code, _now.strftime('%Y-%m-%d %H:%M:%S'), club_id))
        # Beta 117: girar o codigo cancela convites pendentes antigos.
        conn.execute(
            "UPDATE club_invites SET status = 'cancelled' WHERE club_id = ? "
            "AND CAST(status AS TEXT) = 'pending'", (club_id,))
        _club_event(conn, club_id, username, 'invite_code')
    return jsonify({"success": True, "invite_code": code,
                    # Beta 160 (500#225): lideranca ve o novo ciclo.
                    "invite_code_expires_at":
                        _club_invite_code_expires_text(_now),
                    "invite_code_max_uses": CLUB_INVITE_CODE_MAX_USES,
                    # Ciclo 3 (Fase C): patch local do painel.
                    "invite_code_uses_remaining":
                        CLUB_INVITE_CODE_MAX_USES})


@social_bp.route('/clubs/join-by-code', methods=['POST'])
# Beta 134 (500#224): by_ip, idem /clubs/join.
@rate_limit(max_requests=CLUB_JOIN_RATE_LIMIT, window_seconds=SOCIAL_RATE_WINDOW_SECONDS, by_ip=True)
def clubs_join_by_code():
    """Entrar pelo código de convite (respeita ban, limite e rating mínimo). Acesso: logado com codigo de convite valido do clube."""
    data = _json_dict(request.get_json(silent=True))  # Beta 96: corpo nao-objeto nao e 500
    username = session.get('username') or ''
    code = _text_field(data.get('code') or '').strip().upper()
    if not username or not code:
        return jsonify({"error": "Código inválido."}), 400
    # Beta 134 (500#224): lockout por IP+hash do codigo tentado —
    # o codigo cru nunca vira chave nem vai a log. Repetir o mesmo
    # codigo errado trava; codigo valido zera o contador dele.
    _code_key = _club_join_failure_key(
        "code:" + hashlib.sha256(code.encode('utf-8')).hexdigest())
    # Beta 140 (500#225, parcial): balde IP-wide — enumerar codigos
    # diferentes fugia do lockout por codigo; 20 falhas de codigo
    # do mesmo IP em 15 min travam, espiado ANTES da busca no banco.
    _code_ip_key = f"code-ip:{request.remote_addr or 'unknown'}"
    _locked = _club_join_lockout_response(
        _code_ip_key, _CLUB_CODE_IP_MAX_FAILURES)
    if _locked:
        return _locked
    _locked = _club_join_lockout_response(_code_key)
    if _locked:
        return _locked
    with get_db() as conn:
        conn.execute("BEGIN IMMEDIATE")
        # Beta 87 (B1): UPPER() dos dois lados — código legado do backfill
        # é minúsculo e o novo é maiúsculo; antes o código exibido não entrava.
        club = conn.execute(f"SELECT {_CLUB_ROW_COLUMNS} FROM clubs WHERE UPPER(invite_code) = ?", (code,)).fetchone()
        # Beta 160 (500#225): expirado/esgotado/corrompido responde
        # EXATAMENTE como codigo inexistente (mesmo 404, mesma
        # mensagem ja traduzida, conta falha nos dois baldes) — sem
        # oraculo p/ sondar se um codigo vazado ainda existe.
        _code_ok, _code_uses, _code_created = (
            _club_invite_code_state(club) if club else (False, 0, None))
        if not club or not _code_ok:
            club_join_failures.record(_code_key)  # Beta 134 (500#224)
            club_join_failures.record(_code_ip_key)  # Beta 140 (500#225)
            return jsonify({"error": "Código de convite inválido."}), 404
        # Beta 140: acerto zera so o balde do codigo; o IP-wide
        # segue contando (enumeracao com um acerto no meio nao
        # rearma o teto).
        club_join_failures.clear(_code_key)  # Beta 134: acerto zera as falhas
        error = _club_can_join(conn, club, username, allow_closed=True)  # Beta 129 (500#290)
        if error:
            return error
        conn.execute(
            "INSERT INTO club_members (club_id, username, role) VALUES (?, ?, 'member')",
            (club['id'], username))
        # Beta 160 (500#225): uso so e consumido na entrada que
        # deu certo (ban/cheio/ja-membro nao queimam uso), na mesma
        # transacao BEGIN IMMEDIATE da insercao — sem corrida p/
        # dois entrarem no ultimo uso. Legado sem carimbo ganha o
        # carimbo agora (carencia comeca no 1o uso pos-atualizacao
        # se a migracao nao alcancou a linha).
        conn.execute(
            "UPDATE clubs SET invite_code_uses = ?, "
            "invite_code_created_at = ? WHERE id = ?",
            (_code_uses + 1,
             _code_created.strftime('%Y-%m-%d %H:%M:%S')
             if _code_created else _club_now_text(), club['id']))
        recalc_club_member_count(conn, club['id'])  # Beta 137 (300#93)
        _club_join_xp(conn, club['id'], username)  # Beta 72: XP de entrada só 1x
        _club_event(conn, club['id'], username, 'join')
    return jsonify({"success": True, "club_id": club['id']})


def _club_can_join(conn, club, username, allow_closed=False):  # Beta 129 (500#290)
    """Regras comuns de entrada: ban, recrutamento, limite e rating."""
    user = conn.execute(
        f"SELECT COALESCE(rating, {CLUB_RATING_FALLBACK}) AS rating FROM users WHERE CAST(username AS TEXT) = CAST(? AS TEXT)",
        (username,)).fetchone()
    if not user:
        return jsonify({"error": "Usuário não encontrado."}), 404
    if conn.execute("SELECT 1 FROM club_members WHERE club_id = ? AND CAST(username AS TEXT) = CAST(? AS TEXT)",
                    (club['id'], username)).fetchone():  # Beta 99: linha existe = membro, mesmo com cargo corrompido
        return jsonify({"error": "Você já é membro deste clube."}), 400
    if conn.execute("SELECT 1 FROM club_bans WHERE club_id = ? AND CAST(username AS TEXT) = ?",
                    (club['id'], username)).fetchone():
        return jsonify({"error": "Você foi banido deste clube."}), 403
    # Ciclo 13 (adversarial P2): bloqueado nao entra no clube do
    # bloqueador por nenhum caminho deste gargalo (publico, senha,
    # codigo, pedido aprovado, convite aceito) — antes so o aceite
    # de convite conferia o par convidante. Bloqueio com a
    # LIDERANCA (leader) em qualquer sentido recusa generico,
    # sem revelar o bloqueio, sem criar pedido nem consumir uso
    # do codigo (quem chama so grava depois daqui). Oficial que
    # nao e o lider nao fecha o clube alheio.
    if _as_text(club['leader']) != username and block_between(
            conn, _as_text(club['leader']), username):
        return jsonify({"error": "Clube não encontrado."}), 404
    if not allow_closed and not _safe_int(club['recruiting_open'], 0):  # Beta 90/129: convite da lideranca entra mesmo fechado
        return jsonify({"error": "Este clube fechou as entradas por enquanto."}), 403
    # Beta 72: clube cheio é decidido pelo COUNT real, não pelo
    # member_count gravado (que pode estar NULL/desatualizado).
    real_count = conn.execute(
        "SELECT COUNT(*) AS n FROM club_members WHERE club_id = ?",
        (club['id'],)).fetchone()['n']
    _cap = _club_effective_max_members(club['xp'], club['max_members'])
    if real_count >= _cap:  # Beta 352: vagas do nivel contam
        return jsonify({"error": "Este clube está cheio."}), 409
    min_rating = _safe_int(club['min_rating'], 0)  # Beta 80
    if _safe_int(user['rating'], CLUB_RATING_FALLBACK) < min_rating:
        return jsonify({"error": f"Rating mínimo de {min_rating} necessário."}), 403
    # Rodada 350: cla unico neste gargalo cobre join direto,
    # senha, codigo/link, convite aceito e pedido aprovado (o
    # pedido nem nasce: clubs_join chama aqui antes). Conta clubes
    # DISTINTOS (gemea TEXT/BLOB do mesmo clube nao conta duas
    # vezes); legado em varios mantem os clubes e so nao entra em
    # outro ate sair de todos menos um (ja-membro saiu acima).
    _participations = conn.execute(
        "SELECT COUNT(DISTINCT CAST(club_id AS TEXT)) AS n "
        "FROM club_members WHERE CAST(username AS TEXT) = CAST(? AS TEXT)",
        (username,)).fetchone()['n']
    if _safe_int(_participations) >= CLUB_MAX_PARTICIPATIONS:
        return jsonify({"error": CLUB_SINGLE_MESSAGE,
                        "error_code": "club_single"}), 409
    return None

@social_bp.route('/clubs/<int:club_id>/follow', methods=['POST'])
@rate_limit(max_requests=CLUB_FOLLOW_RATE_LIMIT, window_seconds=SOCIAL_RATE_WINDOW_SECONDS)
def clubs_follow(club_id):
    """Segue ou deixa de seguir um clube. Acesso: logado; seguir clube privado so sendo membro,
    deixar de seguir sempre pode.
    """
    if not _id_in_range(club_id):
        return jsonify({"error": "Clube não encontrado."}), 404
    data = _json_dict(request.get_json(silent=True))  # Beta 96: corpo nao-objeto nao e 500
    username = session.get('username') or ''
    if not username:
        return jsonify({"error": "Não autenticado."}), 401
    with get_db() as conn:
        conn.execute("BEGIN IMMEDIATE")  # Beta 72: trava como os demais POSTs
        club = conn.execute("SELECT privacy FROM clubs WHERE id = ?", (club_id,)).fetchone()
        if not club:
            return jsonify({"error": "Clube não encontrado."}), 404
        # Beta 72: seguir clube privado é recusado para não-membro
        # (deixar de seguir continua sempre permitido).
        # Beta 94: privacy em BLOB decodifica antes de comparar (fail-open no seguir).
        if data.get('follow') is True and \
                _as_text(club['privacy']) != 'public' and \
                not _club_role(conn, club_id, username):
            return jsonify({"error": "Este clube é privado."}), 403
        if not (type(data.get('follow')) is bool or data.get('follow') == 'false'):  # Beta 117: 1 nao e True
            return jsonify({"error": "Dados inválidos."}), 400  # Beta 96: ausencia nao desfaz follow
        if data.get('follow') is not True:
            conn.execute("DELETE FROM club_follows WHERE club_id = ? AND CAST(username AS TEXT) = CAST(? AS TEXT)",
                         (club_id, username))
            following = False
        else:
            conn.execute("INSERT INTO club_follows (club_id, username) SELECT ?, ? WHERE NOT EXISTS "
                         "(SELECT 1 FROM club_follows WHERE club_id = ? AND CAST(username AS TEXT) = CAST(? AS TEXT))",  # Beta 124: gemea BLOB nao duplica
                         (club_id, username, club_id, username))
            following = True
        # Ciclo 3 (Fase C): total p/ patch local.
        _followers = conn.execute(
            "SELECT COUNT(*) AS n FROM club_follows WHERE club_id = ?",
            (club_id,)).fetchone()['n']
    return jsonify({"success": True, "following": following,
                    "followers": _safe_int(_followers)})


@social_bp.route('/clubs/<int:club_id>/invite', methods=['POST'])
@rate_limit(max_requests=CLUB_MANAGE_RATE_LIMIT, window_seconds=SOCIAL_RATE_WINDOW_SECONDS)
def clubs_invite_user(club_id):
    """Convidar um jogador (liderança); ele aceita/recusa na lista de clubes. Acesso: lideranca do clube (lider, vice ou colider)."""
    data = _json_dict(request.get_json(silent=True))  # Beta 96: corpo nao-objeto nao e 500
    username = session.get('username') or ''
    invitee = _text_field(data.get('username') or '').strip()
    if not username or not invitee:
        return jsonify({"error": "Dados inválidos."}), 400
    with get_db() as conn:
        conn.execute("BEGIN IMMEDIATE")
        club, role, error = _club_require(conn, club_id, username, officer=True)
        if error:
            return error
        invitee = _canonical_username(conn, invitee)  # Beta 129: caixa trocada resolve
        _child_block = _child_recipient_response(conn, invitee)
        if _child_block:
            return _child_block
        # Ciclo 10 (adversarial P2): convite furava o bloqueio —
        # bloqueado convidava quem o bloqueou e aparecia na lista
        # da vitima (DM/amizade/presente/desafio ja barravam).
        # Bloqueio em qualquer sentido recusa com o mesmo 404 de
        # jogador inexistente, sem revelar o bloqueio.
        if block_between(conn, username, invitee):
            return jsonify({"error": "Jogador não encontrado."}), 404
        if not conn.execute("SELECT 1 FROM users WHERE CAST(username AS TEXT) = CAST(? AS TEXT)", (invitee,)).fetchone():
            return jsonify({"error": "Jogador não encontrado."}), 404
        if _club_role(conn, club_id, invitee):
            return jsonify({"error": "Esse jogador já é membro."}), 400
        # Rodada 350: cla unico tambem no envio do convite (quem ja
        # esta num clube nao recebe convite acionavel p/ outro).
        if conn.execute(
                "SELECT 1 FROM club_members "
                "WHERE CAST(username AS TEXT) = CAST(? AS TEXT)",
                (invitee,)).fetchone():
            return jsonify({"error": "Esse jogador já está em um clube. Ele precisa sair do clube atual para entrar em outro.",
                            "error_code": "club_single"}), 409
        if conn.execute("SELECT 1 FROM club_bans WHERE club_id = ? AND CAST(username AS TEXT) = ?",
                        (club_id, invitee)).fetchone():  # Beta 99 (300#108)
            return jsonify({"error": "Esse jogador está banido do clube."}), 403
        # Beta 72: convite pendente com mais de 30 dias expira e não
        # bloqueia um convite novo.
        # Beta 108 (300#108): a expiração agora vale para o clube todo
        # (antes só para o convidado da vez) e há teto de pendentes —
        # sem ele, a liderança acumulava convites sem limite e a lista
        # do jogador escondia os antigos.
        conn.execute(
            "UPDATE club_invites SET status = 'expired' WHERE club_id = ? "
            "AND CAST(status AS TEXT) = 'pending' "
            f"AND (created_at < datetime('now', '-{CLUB_INVITE_TTL_DAYS} days') OR CAST(created_at AS TEXT) > datetime('now', '+{CLUB_INVITE_FUTURE_TOLERANCE_DAYS} day') OR datetime(CAST(created_at AS TEXT)) IS NULL)", (club_id,))  # Beta 115 fail-closed
        if conn.execute(
                "SELECT 1 FROM club_invites WHERE club_id = ? AND CAST(invitee AS TEXT) = ? AND CAST(status AS TEXT) = 'pending'",
                (club_id, invitee)).fetchone():
            return jsonify({"error": "Já existe um convite pendente para esse jogador."}), 409
        pending_invites = conn.execute(
            "SELECT COUNT(*) AS n FROM club_invites WHERE club_id = ? AND CAST(status AS TEXT) = 'pending'",
            (club_id,)).fetchone()['n']
        if _safe_int(pending_invites) >= CLUB_PENDING_INVITES_LIMIT:
            return jsonify({"error": "Este clube já tem muitos convites pendentes. Aguarde respostas ou a expiração deles."}), 409
        cursor = conn.cursor()
        cursor.execute(
            "INSERT INTO club_invites (club_id, inviter, invitee) VALUES (?, ?, ?)",
            (club_id, username, invitee))
        invite_id = cursor.lastrowid
        _club_event(conn, club_id, username, 'invite', invitee)
    return jsonify({"success": True, "invite_id": invite_id})


@social_bp.route('/clubs/invites/me', methods=['GET'])
@rate_limit(max_requests=CLUB_MY_INVITES_RATE_LIMIT, window_seconds=SOCIAL_RATE_WINDOW_SECONDS)
def clubs_my_invites():
    """Convites de clube pendentes recebidos. Acesso: logado destinatario dos convites."""
    username = session.get('username') or ''
    if not username:
        return jsonify({"error": "Não autenticado."}), 401
    with get_db() as conn:
        rows = conn.execute(f"""
            SELECT i.id, i.club_id, i.inviter, c.name AS club_name, c.badge_id
            FROM club_invites i JOIN clubs c ON c.id = i.club_id
            WHERE CAST(i.invitee AS TEXT) = ? AND CAST(i.status AS TEXT) = 'pending'
              AND i.created_at >= datetime('now', '-{CLUB_INVITE_TTL_DAYS} days') AND CAST(i.created_at AS TEXT) <= datetime('now', '+{CLUB_INVITE_FUTURE_TOLERANCE_DAYS} day')
              AND NOT EXISTS (SELECT 1 FROM user_blocks ub
                              WHERE (CAST(ub.blocker AS TEXT) = CAST(? AS TEXT)
                                     AND CAST(ub.blocked AS TEXT) = CAST(i.inviter AS TEXT))
                                 OR (CAST(ub.blocker AS TEXT) = CAST(i.inviter AS TEXT)
                                     AND CAST(ub.blocked AS TEXT) = CAST(? AS TEXT)))  -- Ciclo 12: os dois sentidos somem da lista
            ORDER BY i.id DESC LIMIT ?
        """, (username, username, username, CLUB_MY_INVITES_LIMIT)).fetchall()  # Beta 108 (300#108): era LIMIT 20 e escondia convites antigos ainda válidos; Ciclo 10: convite de quem eu bloqueei some da lista (pendente antigo incluso)
        _inv_ids = player_identities(conn, [r['inviter'] for r in rows])  # Beta 294
    return jsonify({"success": True, "invites": [{'id': r['id'], 'club_id': r['club_id'],  # Beta 94: dict(r) cru derrubava com BLOB
                                                  'inviter': _as_text(r['inviter']),
                                                  'inviter_display_name': display_name_of(_inv_ids, r['inviter']),  # Beta 294
                                                  'inviter_banner': banner_of(_inv_ids, r['inviter']),  # Beta 294
                                                  'club_name': _as_text(r['club_name']),
                                                  'badge_id': _safe_int(r['badge_id'], CLUB_BADGE_ID_DEFAULT)} for r in rows]})


@social_bp.route('/clubs/invites/<int:invite_id>/respond', methods=['POST'])
@rate_limit(max_requests=CLUB_MANAGE_RATE_LIMIT, window_seconds=SOCIAL_RATE_WINDOW_SECONDS)
def clubs_respond_invite(invite_id):
    """Aceita ou recusa convite de clube pendente. Acesso: logado destinatario; quem convidou
    precisa seguir na lideranca.
    """
    if not _id_in_range(invite_id):
        return jsonify({"error": "Convite não encontrado."}), 404
    data = _json_dict(request.get_json(silent=True))  # Beta 96: corpo nao-objeto nao e 500
    username = session.get('username') or ''
    accept = data.get('accept')
    if not isinstance(accept, bool):  # Beta 95: 'true'/1/ausente não vira recusa destrutiva
        return jsonify({"error": "Resposta inválida."}), 400
    if not username:
        return jsonify({"error": "Não autenticado."}), 401
    with get_db() as conn:
        conn.execute("BEGIN IMMEDIATE")
        invite = conn.execute(
            f"SELECT {_CLUB_INVITE_ROW_COLUMNS} FROM club_invites WHERE id = ? AND CAST(invitee AS TEXT) = ? AND CAST(status AS TEXT) = 'pending'",
            (invite_id, username)).fetchone()
        if not invite:
            return jsonify({"error": "Convite não encontrado."}), 404
        # Beta 72: convite com mais de 30 dias expira e não é aceitável.
        if _timestamp_expired(invite['created_at'], days=CLUB_INVITE_TTL_DAYS):  # Beta 115 fail-closed
            conn.execute(
                "UPDATE club_invites SET status = 'expired' WHERE id = ? AND CAST(status AS TEXT) = 'pending'",
                (invite_id,))
            return jsonify({"error": "Este convite expirou."}), 410
        club = conn.execute(f"SELECT {_CLUB_ROW_COLUMNS} FROM clubs WHERE id = ?", (invite['club_id'],)).fetchone()
        if not club:
            return jsonify({"error": "Clube não encontrado."}), 404
        if accept:
            # Ciclo 12 (adversarial P3): convite pendente nao aceita
            # depois do bloqueio em nenhum sentido (o envio ja barra
            # desde o ciclo 10); mesmo 404 de convite inexistente,
            # sem revelar o bloqueio. Recusar segue livre.
            if block_between(conn, _as_text(invite['inviter']), username):
                return jsonify({"error": "Convite não encontrado."}), 404
            # Beta 131 (500#293): quem convidou precisa AINDA ser
            # lideranca (quem pode convidar) e membro com conta —
            # convite de oficial rebaixado/expulso nao abre a porta
            # (inclusive de clube fechado). Recusar segue livre e o
            # convite nao e consumido aqui (expira em 30 dias).
            _inviter = _as_text(invite['inviter'])
            if not conn.execute(
                    "SELECT 1 FROM users WHERE CAST(username AS TEXT) = CAST(? AS TEXT)",
                    (_inviter,)).fetchone():
                return jsonify({"error": "Quem convidou não foi encontrado."}), 404
            if not _club_is_officer(_club_role(conn, club['id'], _inviter)):
                return jsonify({"error": "Quem convidou não faz mais parte da liderança do clube."}), 403
            # Beta 133 (500#248): ja membro consome o convite como
            # aceito em vez de deixa-lo pendente/acionavel por 30 dias.
            if conn.execute(
                    "SELECT 1 FROM club_members WHERE club_id = ? AND CAST(username AS TEXT) = CAST(? AS TEXT)",
                    (club['id'], username)).fetchone():
                claimed_member = conn.execute(
                    "UPDATE club_invites SET status = 'accepted' WHERE id = ? AND CAST(status AS TEXT) = 'pending'",
                    (invite_id,))
                if claimed_member.rowcount != 1:
                    return jsonify({"error": "Convite já respondido."}), 409
                return jsonify({"success": True, "accepted": True,
                                "already_member": True, "club_id": invite['club_id']})
            error = _club_can_join(conn, club, username, allow_closed=True)  # Beta 129 (500#290)
            if error:
                return error
        claimed = conn.execute(
            "UPDATE club_invites SET status = ? WHERE id = ? AND CAST(status AS TEXT) = 'pending'",
            ('accepted' if accept else 'declined', invite_id))
        if claimed.rowcount != 1:
            return jsonify({"error": "Convite já respondido."}), 409
        if accept:
            conn.execute(
                "INSERT INTO club_members (club_id, username, role) VALUES (?, ?, 'member')",
                (club['id'], username))
            recalc_club_member_count(conn, club['id'])  # Beta 137 (300#93)
            _club_join_xp(conn, club['id'], username)  # Beta 72: XP de entrada só 1x
            _club_event(conn, club['id'], username, 'join')
    return jsonify({"success": True, "accepted": accept,
                    "club_id": invite['club_id'] if accept else None})


@social_bp.route('/clubs/<int:club_id>/donate', methods=['POST'])
@rate_limit(max_requests=CLUB_DONATE_RATE_LIMIT,
            window_seconds=CLUB_ECONOMY_RATE_WINDOW_SECONDS)
def clubs_donate(club_id):
    """Doar Camarcoins ao cofre do clube (débito guardado por saldo). Acesso: membro do clube, doando do proprio saldo."""
    data = _json_dict(request.get_json(silent=True))  # Beta 96: corpo nao-objeto nao e 500
    username = session.get('username') or ''
    amount = parse_bounded_integer(data.get('amount'),
                                   CLUB_DONATE_MIN_AMOUNT,
                                   CLUB_DONATE_MAX_AMOUNT)
    if not username or amount is None:
        return jsonify({"error": "Valor inválido."}), 400
    with get_db() as conn:
        conn.execute("BEGIN IMMEDIATE")
        club, role, error = _club_require(conn, club_id, username)
        if error:
            return error
        # Beta 93: sem CAST, coins em texto 'abc' passava na guarda (TEXT >
        # INTEGER no SQLite) e o débito cunhava moedas do nada (saldo -100).
        # Beta 121: idem presente — moeda inicial não doa nas primeiras
        # 24 h da conta (a guarda exige valor + travado).
        locked = _welcome_coins_locked(conn, username)
        debit = conn.execute(
            "UPDATE users SET coins = COALESCE(CAST(coins AS INTEGER), 0) - ? WHERE CAST(username AS TEXT) = CAST(? AS TEXT) AND COALESCE(CAST(coins AS INTEGER), 0) >= ?",
            (amount, username, amount + locked))
        if debit.rowcount != 1:
            return jsonify({"error": "Saldo insuficiente."}), 400
        conn.execute("UPDATE clubs SET treasury = CASE WHEN COALESCE(CAST(treasury AS INTEGER), 0) > 2147483647 - ? THEN 2147483647 ELSE COALESCE(CAST(treasury AS INTEGER), 0) + ? END WHERE id = ?", (amount, amount, club_id))  # Beta 93; Ciclo 10: clamp int4
        conn.execute(
            "UPDATE club_members SET donated = CASE WHEN COALESCE(CAST(donated AS INTEGER), 0) > 2147483647 - ? THEN 2147483647 ELSE COALESCE(CAST(donated AS INTEGER), 0) + ? END WHERE club_id = ? AND CAST(username AS TEXT) = CAST(? AS TEXT)",
            (amount, amount, club_id, username))
        # Beta 140 (500#295): teto de XP de doacao por clube/dia.
        # O cofre recebe o valor inteiro sempre; so o XP e limitado
        # ao restante do dia. Ja creditado hoje = soma, evento a
        # evento, de detail saneado // 10 (detail e o valor doado;
        # corrompido/negativo/gigante e clampado p/ [0, 100000]).
        _today = _utcnow_naive().strftime('%Y-%m-%d')
        _xp_used_today = sum(
            min(max(_safe_int(_row['detail']), 0),
                CLUB_DONATE_MAX_AMOUNT) // CLUB_DONATE_COINS_PER_XP
            for _row in conn.execute(
                "SELECT detail FROM club_events WHERE club_id = ? "
                "AND CAST(kind AS TEXT) = 'donate' "
                "AND substr(CAST(created_at AS TEXT), 1, 10) = ?",
                (club_id, _today)))
        # Beta 146 (500#328): o livro-razao guarda o XP creditado
        # mesmo se a purga apagar o evento; vale o MAIOR dos dois
        # totais (evento e livro contam a mesma doacao, somar os
        # dois cobraria em dobro).
        _xp_used_today = max(
            _xp_used_today,
            club_xp_ledger_day_totals(conn, club_id, 'donate', _today)[1])
        _xp_awarded = min(amount // CLUB_DONATE_COINS_PER_XP,
                          max(0, CLUB_DONATE_XP_DAILY_CAP - _xp_used_today))
        _club_xp(conn, club_id, _xp_awarded)
        _event_id = _club_event(conn, club_id, username, 'donate', str(amount))
        club_xp_ledger_record(
            conn, club_xp_ledger_key('donate-event', _event_id),
            club_id, 'donate', _today, _xp_awarded)
        treasury = conn.execute(
            "SELECT COALESCE(CAST(treasury AS INTEGER), 0) AS treasury FROM clubs WHERE id = ?", (club_id,)).fetchone()['treasury']  # Beta 93
        # Ciclo 3 (Fase C): saldo novo (topo ficava velho), XP/nivel
        # e doado total p/ patch local sem recarregar.
        _coins = conn.execute(
            "SELECT COALESCE(CAST(coins AS INTEGER), 0) AS coins "
            "FROM users WHERE CAST(username AS TEXT) = CAST(? AS TEXT)",
            (username,)).fetchone()['coins']
        _record_ledger(conn, username, 'camarcoins', -amount,
                       _safe_int(_coins), 'club_donate', 'club',
                       club_id, detail='Doação ao cofre do clube')
        # Ciclo 4: contribution aditivo (mesma consulta que lia o
        # donated; +0 SQL) p/ o patch do top contribuidores.
        _contribution, _checkins_now, _donated = \
            _club_member_contribution(conn, club_id, username)
        # Ciclo 5: records parcial (so top_donor pode mudar ao doar;
        # +1 SQL) p/ a linha Recordes nao ficar velha no patch.
        _holder, _holder_name = _club_record_holder(
            conn, club_id, 'donated')
        _state = _club_action_state(conn, club_id)
    return jsonify({"success": True, "treasury": treasury, "xp_awarded": _xp_awarded,
                    "donate_xp_cap_remaining_today": max(
                        0, CLUB_DONATE_XP_DAILY_CAP
                        - _xp_used_today - _xp_awarded),  # Beta 352
                    "coins": _safe_int(_coins),
                    "donated": _safe_int(_donated),
                    "contribution": _contribution,
                    "records": {"top_donor": _holder,
                                "top_donor_display_name": _holder_name},
                    **_state})


@social_bp.route('/clubs/<int:club_id>/treasury/upgrade', methods=['POST'])
@rate_limit(max_requests=CLUB_ECONOMY_WRITE_RATE_LIMIT,
            window_seconds=CLUB_ECONOMY_RATE_WINDOW_SECONDS)
def clubs_treasury_upgrade(club_id):
    """Gastar o cofre: +10 vagas (500) ou +100 XP (300). Acesso: lider ou vice-lider do clube."""
    data = _json_dict(request.get_json(silent=True))  # Beta 96: corpo nao-objeto nao e 500
    username = session.get('username') or ''
    kind = _text_field(data.get('kind') or '')
    costs = {'slots': CLUB_TREASURY_SLOTS_COST}
    if kind == 'xp':
        # Beta 352: cofre nao vende mais XP (contava duas vezes).
        return jsonify({"error": "O cofre não compra XP: XP vem da atividade do clã e das doações (1 XP a cada 10 camarcoins). O cofre compra vagas."}), 400
    if not username or kind not in costs:
        return jsonify({"error": "Upgrade inválido."}), 400
    with get_db() as conn:
        conn.execute("BEGIN IMMEDIATE")
        club, role, error = _club_require(conn, club_id, username, officer=True)
        if error:
            return error
        # Beta 72: gastar o cofre é só líder/vice, não colíder.
        if role not in ('leader', 'vice'):
            return jsonify({"error": "Somente líder ou vice-líder gasta o cofre."}), 403
        # Beta 140 (500#296): no maximo 3 upgrades de XP por clube/
        # dia (eventos upgrade com detail 'xp' de hoje); o 4o e 409
        # ANTES de qualquer debito do cofre. Upgrade de vagas livre.
        if kind == 'xp':
            _today = _utcnow_naive().strftime('%Y-%m-%d')
            _xp_upgrades_today = conn.execute(
                "SELECT COUNT(*) AS n FROM club_events WHERE club_id = ? "
                "AND CAST(kind AS TEXT) = 'upgrade' "
                "AND CAST(detail AS TEXT) = 'xp' "
                "AND substr(CAST(created_at AS TEXT), 1, 10) = ?",
                (club_id, _today)).fetchone()['n']
            # Beta 146 (500#328): livro-razao sobrevive a purga do
            # autor; maior dos dois (mesmo upgrade nos dois).
            _xp_upgrades_today = max(
                _safe_int(_xp_upgrades_today),
                club_xp_ledger_day_totals(conn, club_id, 'upgrade', _today)[0])
            if _xp_upgrades_today >= CLUB_XP_UPGRADES_PER_DAY:
                return jsonify({"error": "O clube já fez 3 upgrades de XP hoje. Tente de novo amanhã."}), 409
        # Beta 86: stored_int é o valor como o CAST do banco enxerga a linha
        # (texto podre vira 0 nos dois lados) — a guarda casa até a linha
        # corrompida, que o upgrade cura para current_max + 10.
        stored_int = _safe_int(club['max_members'], 0)
        current_max = stored_int or CLUB_DEFAULT_MAX_MEMBERS
        if kind == 'slots' and current_max >= CLUB_MAX_MEMBERS_UPGRADE_CAP:
            return jsonify({"error": "O clube já está no limite de 5000 vagas."}), 400
        # Beta 86: o teto de vagas é gravado guardado pelo valor lido
        # (CAST casa também linha com texto podre) — no PostgreSQL a trava
        # global não serializa contra todo caminho, e dois upgrades
        # simultâneos gravando o teto absoluto perdiam um deles. A guarda
        # vem antes do débito; se não casa, rollback desfaz tudo.
        if kind == 'slots':
            upgraded = conn.execute(
                "UPDATE clubs SET max_members = ? WHERE id = ? AND CAST(max_members AS INTEGER) = ?",
                (min(CLUB_MAX_MEMBERS_UPGRADE_CAP,
                     current_max + CLUB_TREASURY_SLOTS_PER_UPGRADE),
                 club_id, stored_int))
            if upgraded.rowcount != 1:
                conn.rollback()
                return jsonify({"error": "O clube mudou; tente de novo."}), 409
        # Beta 93: sem CAST, treasury em texto 'abc' passava na guarda e o
        # upgrade saía de graça deixando o cofre negativo.
        paid = conn.execute(
            "UPDATE clubs SET treasury = COALESCE(CAST(treasury AS INTEGER), 0) - ? "
            "WHERE id = ? AND COALESCE(CAST(treasury AS INTEGER), 0) >= ?",
            (costs[kind], club_id, costs[kind]))
        if paid.rowcount != 1:
            conn.rollback()  # Beta 86: desfaz o teto já gravado acima
            return jsonify({"error": "Cofre insuficiente."}), 400
        if kind == 'xp':
            _club_xp(conn, club_id, CLUB_TREASURY_XP_PER_UPGRADE)
        _event_id = _club_event(conn, club_id, username, 'upgrade', kind)
        if kind == 'xp':
            # Beta 146 (500#328): marca no livro-razao (ver teto acima).
            club_xp_ledger_record(
                conn, club_xp_ledger_key('upgrade-event', _event_id),
                club_id, 'upgrade', _utcnow_naive().strftime('%Y-%m-%d'),
                CLUB_TREASURY_XP_PER_UPGRADE)
        _state = _club_action_state(conn, club_id)  # Ciclo 3 (Fase C)
    return jsonify({"success": True, "kind": kind, **_state})


@social_bp.route('/clubs/<int:club_id>/checkin', methods=['POST'])
@rate_limit(max_requests=CLUB_ECONOMY_WRITE_RATE_LIMIT,
            window_seconds=CLUB_ECONOMY_RATE_WINDOW_SECONDS)
def clubs_checkin(club_id):
    """Check-in diário do membro: +2 XP ao clube, uma vez por dia. Acesso: membro do clube (so o proprio check-in)."""
    import datetime
    username = session.get('username') or ''
    if not username:
        return jsonify({"error": "Não autenticado."}), 401
    today = _utcnow_naive().strftime('%Y-%m-%d')
    with get_db() as conn:
        conn.execute("BEGIN IMMEDIATE")
        club, role, error = _club_require(conn, club_id, username)
        if error:
            return error
        # Beta 97: sair e voltar apaga last_checkin; o histórico em
        # club_events (que sobrevive à saída) é quem barra o 2º XP do dia.
        # Beta 146 (500#328): o livro-razao barra tambem pos-reset/
        # exclusao, quando a purga apagou o evento do autor.
        _ledger_key = club_xp_ledger_key(
            'checkin', club_id, _as_text(username).casefold(), today)
        already = club_xp_ledger_seen(conn, _ledger_key) or conn.execute(
            # Beta 116 (S5): CAST casa actor/kind/created_at em BLOB
            # (check-in repetia o XP no mesmo dia).
            "SELECT 1 FROM club_events WHERE club_id = ? AND CAST(actor AS TEXT) = ? "
            "AND CAST(kind AS TEXT) = 'checkin' "
            "AND substr(CAST(created_at AS TEXT), 1, 10) = ? LIMIT 1",
            (club_id, username, today)).fetchone()
        if already:
            return jsonify({"error": "Presença do dia já marcada."}), 409
        # Beta 72: last_checkin NULL não trava o check-in para sempre.
        claimed = conn.execute(
            "UPDATE club_members SET last_checkin = ?, "
            "checkins = COALESCE(CAST(checkins AS INTEGER), 0) + 1 "
            "WHERE club_id = ? AND CAST(username AS TEXT) = CAST(? AS TEXT) "
            "AND (last_checkin IS NULL OR CAST(last_checkin AS TEXT) != ?)",
            (today, club_id, username, today))
        # Beta 125: membro gemeo TEXT+BLOB atualiza 2 linhas; exigir
        # rowcount == 1 consumia o dia (UPDATE gravado) sem pagar XP.
        if claimed.rowcount < 1:
            return jsonify({"error": "Presença do dia já marcada."}), 409
        _club_xp(conn, club_id, CLUB_CHECKIN_XP)
        club_xp_ledger_record(conn, _ledger_key, club_id, 'checkin', today,
                              CLUB_CHECKIN_XP)
        _club_event(conn, club_id, username, 'checkin')
        # Ciclo 3 (Fase C): checkins/XP p/ patch local.
        # Ciclo 4: contribution aditivo, idem doar (+0 SQL).
        _contribution, _checkins, _donated_now = \
            _club_member_contribution(conn, club_id, username)
        # Ciclo 5: records parcial (so most_checkins muda; +1 SQL).
        _holder, _holder_name = _club_record_holder(
            conn, club_id, 'checkins')
        _state = _club_action_state(conn, club_id)
    return jsonify({"success": True,
                    "checkins": _safe_int(_checkins),
                    "contribution": _contribution,
                    "records": {
                        "most_checkins": _holder,
                        "most_checkins_display_name": _holder_name},
                    **_state})


@social_bp.route('/clubs/<int:club_id>/goal/claim', methods=['POST'])
@rate_limit(max_requests=CLUB_ECONOMY_WRITE_RATE_LIMIT,
            window_seconds=CLUB_ECONOMY_RATE_WINDOW_SECONDS)
def clubs_claim_goal(club_id):
    """Resgatar a meta semanal uma vez por semana (+30 XP ao clube). Acesso: membro do clube."""
    import datetime
    username = session.get('username') or ''
    if not username:
        return jsonify({"error": "Não autenticado."}), 401
    with get_db() as conn:
        conn.execute("BEGIN IMMEDIATE")
        club, role, error = _club_require(conn, club_id, username)
        if error:
            return error
        # Beta 72: calcular só o necessário (sem montar o payload inteiro
        # sob BEGIN IMMEDIATE) e contar só PvP da semana-calendário.
        goal = max(CLUB_WEEKLY_GOAL_MIN,
                   _safe_int(club['weekly_goal'], CLUB_WEEKLY_GOAL_DEFAULT))
        if _club_week_games(conn, club_id) < goal:
            return jsonify({"error": "Meta semanal ainda não atingida."}), 400
        week_key = _club_week_key(_utcnow_naive())  # Beta 79
        # Beta 72: goal_claimed_week NULL não trava o resgate para sempre.
        claimed = conn.execute(
            # Beta 116 (S5): CAST casa goal_claimed_week em BLOB (a meta
            # semanal era resgatável de novo na mesma semana).
            "UPDATE clubs SET goal_claimed_week = ? WHERE id = ? "
            "AND (goal_claimed_week IS NULL OR CAST(goal_claimed_week AS TEXT) != ?)",
            (week_key, club_id, week_key))
        if claimed.rowcount != 1:
            return jsonify({"error": "Meta desta semana já resgatada."}), 409
        _club_xp(conn, club_id, CLUB_WEEKLY_GOAL_XP)
        _club_event(conn, club_id, username, 'goal_claimed')
        _state = _club_action_state(conn, club_id)  # Ciclo 3 (Fase C)
    return jsonify({"success": True, "xp_awarded": CLUB_WEEKLY_GOAL_XP,
                    "goal_claimed": True, **_state})


@social_bp.route('/clubs/<int:club_id>/polls', methods=['POST'])
@rate_limit(max_requests=CLUB_POLL_MANAGE_RATE_LIMIT, window_seconds=SOCIAL_RATE_WINDOW_SECONDS)
def clubs_create_poll(club_id):
    """Cria enquete do clube com 2 a 10 opcoes. Acesso: lideranca do clube (lider, vice ou
    colider).
    """
    data = _json_dict(request.get_json(silent=True))  # Beta 96: corpo nao-objeto nao e 500
    username = session.get('username') or ''
    question = data.get('question')
    question = _text_field(question).strip()[:CLUB_POLL_QUESTION_MAX_CHARS]  # Beta 99: surrogate não vira 500
    # Beta 72: options precisa ser lista de strings (2 a 10, não vazias);
    # antes uma string virava opções letra a letra e dict quebrava.
    raw_options = data.get('options')
    if not isinstance(raw_options, list) or not CLUB_POLL_OPTIONS_MIN <= len(raw_options) <= CLUB_POLL_OPTIONS_MAX or \
            any(not isinstance(o, str) or not o.strip() for o in raw_options):
        return jsonify({"error": "Enquete precisa de 2 a 10 opções de texto."}), 400
    options = [_text_field(o).strip()[:CLUB_POLL_OPTION_MAX_CHARS] for o in raw_options]  # Beta 99: idem nas opções
    # Beta 108 (300#110): opções repetidas (mesmo texto com caixa/espaço
    # diferente) eram aceitas e o resultado ficava ilegível.
    # Ciclo 12 (adversarial P3): dedup pelo esqueleto confusavel —
    # 'Sim' x 'S\u0456m' (cirilico) sao a mesma opcao na tela.
    # Acento latino segue distinto no esqueleto ('Sim' x 'Sim' com
    # acento nao colidem), como no resto dos nomes.
    # Ciclo 13 (adversarial P3): variation selector (U+FE0F etc.)
    # e Cf nao criam opcao 'diferente' — fora da chave de dedup.
    # Acento latino segue distinto ('Sim' x 'Sim' acentuado).
    def _poll_option_key(option):
        return confusable_skeleton(''.join(
            ch for ch in option
            if not ('\ufe00' <= ch <= '\ufe0f'
                    or '\U000e0100' <= ch <= '\U000e01ef'
                    or unicodedata.category(ch) == 'Cf')))
    if len({_poll_option_key(o) for o in options}) != len(options):
        return jsonify({"error": "Enquete não pode ter opções repetidas."}), 400
    if not username or not question:
        return jsonify({"error": "Enquete precisa de pergunta e 2 opções."}), 400
    # Ciclo 11 (P3): pergunta/opcoes sem bidi/Cf, como nos chats.
    if _message_has_unsafe_chars(question) or \
            any(_message_has_unsafe_chars(o) for o in options):
        return jsonify({"error": "Enquete precisa de pergunta e 2 opções."}), 400
    with get_db() as conn:
        conn.execute("BEGIN IMMEDIATE")
        club, role, error = _club_require(conn, club_id, username, officer=True)
        if error:
            return error
        # Beta 108 (300#110): enquete aberta expira em 30 dias e há teto
        # de abertas por clube (antes acumulava sem limite nem prazo).
        # A varredura é em Python porque created_at corrompido ('lixo')
        # vence a comparação de texto no SQL e nunca expiraria.
        open_polls = 0
        for poll_row in conn.execute(
                "SELECT id, created_at FROM club_polls WHERE club_id = ? "
                "AND CAST(status AS TEXT) = 'open'", (club_id,)).fetchall():
            # Beta 116 (S7): fail-closed p/ futuro/ilegível/BLOB.
            if _timestamp_expired(poll_row['created_at'],
                                  days=CLUB_POLL_MAX_AGE_DAYS):
                conn.execute(
                    "UPDATE club_polls SET status = 'closed' WHERE id = ? "
                    "AND CAST(status AS TEXT) = 'open'", (poll_row['id'],))
            else:
                open_polls += 1
        if open_polls >= CLUB_OPEN_POLLS_LIMIT:
            return jsonify({"error": "Este clube já tem muitas enquetes abertas. Encerre uma antes de criar outra."}), 409
        cursor = conn.cursor()
        cursor.execute(
            "INSERT INTO club_polls (club_id, question, options, created_by) VALUES (?, ?, ?, ?)",
            (club_id, question, json.dumps(options), username))
        poll_id = cursor.lastrowid
        _club_daily_xp(conn, club_id, 'poll')  # Beta 72: +5 XP só 1x/dia
        _club_event(conn, club_id, username, 'poll', question)
        # Ciclo 3 (Fase C): enquete criada + estado p/ patch local.
        _poll = _club_poll_dict(conn, poll_id, username)
        _state = _club_action_state(conn, club_id)
    return jsonify({"success": True, "poll_id": poll_id,
                    "poll": _poll, **_state})


@social_bp.route('/clubs/<int:club_id>/polls/<int:poll_id>/vote', methods=['POST'])
@rate_limit(max_requests=CLUB_POLL_VOTE_RATE_LIMIT, window_seconds=SOCIAL_RATE_WINDOW_SECONDS)
def clubs_vote_poll(club_id, poll_id):
    """Vota (ou troca o voto) numa enquete aberta do clube. Acesso: membro nao silenciado."""
    if not _id_in_range(poll_id):
        return jsonify({"error": "Enquete não encontrada."}), 404
    data = _json_dict(request.get_json(silent=True))  # Beta 96: corpo nao-objeto nao e 500
    username = session.get('username') or ''
    option = parse_bounded_integer(data.get('option_index'), 0, CLUB_POLL_OPTION_INDEX_MAX)  # Beta 72: até 10 opções
    if not username or option is None:
        return jsonify({"error": "Voto inválido."}), 400
    with get_db() as conn:
        conn.execute("BEGIN IMMEDIATE")
        club, role, error = _club_require(conn, club_id, username)
        if error:
            return error
        # Beta 131: silenciado nao vota — mesma checagem de mute
        # das mensagens do clube/guerra.
        _voter = conn.execute(
            "SELECT muted_until FROM club_members WHERE club_id = ? AND CAST(username AS TEXT) = CAST(? AS TEXT)",
            (club_id, username)).fetchone()
        if _club_is_muted(_voter):
            return jsonify({"error": "Você está silenciado neste clube por enquanto."}), 403
        poll = conn.execute(
            "SELECT options, status, created_at FROM club_polls WHERE id = ? AND club_id = ?",
            (poll_id, club_id)).fetchone()
        # Beta 108 (300#110): status em BLOB recusava voto em enquete
        # aberta; enquete com mais de 30 dias (ou data corrompida)
        # encerra aqui e não aceita voto novo.
        if not poll or _as_text(poll['status']) != 'open':
            return jsonify({"error": "Enquete encerrada."}), 400
        # Beta 116 (S7): idem — created_at futuro não vota para sempre.
        if _timestamp_expired(poll['created_at'], days=CLUB_POLL_MAX_AGE_DAYS):
            conn.execute(
                "UPDATE club_polls SET status = 'closed' WHERE id = ? "
                "AND CAST(status AS TEXT) = 'open'", (poll_id,))
            return jsonify({"error": "Enquete encerrada."}), 400
        # Beta 117: valida contra as opcoes exibidas (so strings).
        if option >= len([o for o in _safe_json_list(poll['options']) if isinstance(o, str)]):
            return jsonify({"error": "Opção inválida."}), 400
        # Beta 119: voto em BLOB nao casa a PK do INSERT OR IGNORE e o
        # voto contava duas vezes. Insere so se nao ha voto (via CAST);
        # o UPDATE abaixo move todas as linhas da conta para a opcao.
        conn.execute(
            "INSERT INTO club_poll_votes (poll_id, username, option_index) SELECT ?, ?, ? "
            "WHERE NOT EXISTS (SELECT 1 FROM club_poll_votes WHERE poll_id = ? "
            "AND CAST(username AS TEXT) = CAST(? AS TEXT))",
            (poll_id, username, option, poll_id, username))
        conn.execute(
            "UPDATE club_poll_votes SET option_index = ? WHERE poll_id = ? AND CAST(username AS TEXT) = CAST(? AS TEXT)",
            (option, poll_id, username))
        # Ciclo 3 (Fase C): recontagem p/ patch local.
        _poll = _club_poll_dict(conn, poll_id, username)
    return jsonify({"success": True, "poll_id": poll_id,
                    "votes": _poll['votes'] if _poll else [],
                    "my_vote": _poll['my_vote'] if _poll else option,
                    "poll": _poll})


@social_bp.route('/clubs/<int:club_id>/polls/<int:poll_id>/close', methods=['POST'])
@rate_limit(max_requests=CLUB_POLL_MANAGE_RATE_LIMIT, window_seconds=SOCIAL_RATE_WINDOW_SECONDS)
def clubs_close_poll(club_id, poll_id):
    """Encerra uma enquete aberta do clube. Acesso: lideranca do clube (lider, vice ou colider)."""
    if not _id_in_range(poll_id):
        return jsonify({"error": "Enquete não encontrada."}), 404
    username = session.get('username') or ''
    if not username:
        return jsonify({"error": "Não autenticado."}), 401
    with get_db() as conn:
        conn.execute("BEGIN IMMEDIATE")
        club, role, error = _club_require(conn, club_id, username, officer=True)
        if error:
            return error
        closed = conn.execute(
            # Beta 108: CAST casa status gravado em BLOB (família 300#110).
            "UPDATE club_polls SET status = 'closed' WHERE id = ? AND club_id = ? AND CAST(status AS TEXT) = 'open'",
            (poll_id, club_id))
        if closed.rowcount != 1:
            return jsonify({"error": "Enquete não encontrada ou já encerrada."}), 404
        _poll = _club_poll_dict(conn, poll_id, username)  # Ciclo 3 (Fase C)
    return jsonify({"success": True, "poll_id": poll_id,
                    "status": "closed", "poll": _poll})


@social_bp.route('/clubs/<int:club_id>/events', methods=['POST'])
@rate_limit(max_requests=CLUB_EVENT_CREATE_RATE_LIMIT, window_seconds=SOCIAL_RATE_WINDOW_SECONDS)
def clubs_create_event(club_id):
    """Evento agendado do clube (data/hora em texto ISO simples). Acesso: lideranca do clube (lider, vice ou colider)."""
    import datetime
    data = _json_dict(request.get_json(silent=True))  # Beta 96: corpo nao-objeto nao e 500
    username = session.get('username') or ''
    title = data.get('title')
    title = _text_field(title).strip()[:CLUB_CALENDAR_EVENT_TITLE_MAX_CHARS]  # Beta 99: surrogate não vira 500
    # Beta 72: data validada e normalizada (ISO com T/Z/offset aceito);
    # evento no passado é recusado.
    starts_dt = None
    raw_start = data.get('starts_at')
    if isinstance(raw_start, str) and raw_start.strip():
        text = raw_start.strip()
        try:
            starts_dt = datetime.datetime.fromisoformat(text.replace('Z', '+00:00'))
            if starts_dt.tzinfo is not None:
                # Ciclo 12 (adversarial P3): offset extremo empurra a
                # conversao p/ fora do ano 1-9999 e o astimezone
                # levantava OverflowError sem tratamento (500).
                starts_dt = starts_dt.astimezone(
                    datetime.timezone.utc).replace(tzinfo=None)
        except (ValueError, OverflowError):
            starts_dt = None
    if not username or not title or starts_dt is None:
        return jsonify({"error": "Evento inválido."}), 400
    if _message_has_unsafe_chars(title):  # Ciclo 11 (P3)
        return jsonify({"error": "Evento inválido."}), 400
    if starts_dt < _utcnow_naive():
        return jsonify({"error": "Evento no passado não pode ser criado."}), 400
    # Beta 108 (300#111): data absurda (ano 9999) era aceita e o evento
    # ficava "futuro" para sempre no payload. Teto de ~1 ano.
    if starts_dt > _utcnow_naive() + datetime.timedelta(days=CLUB_EVENT_MAX_AHEAD_DAYS):
        return jsonify({"error": "Evento muito distante. Agende no máximo 1 ano à frente."}), 400
    starts_at = starts_dt.strftime('%Y-%m-%d %H:%M:%S')
    with get_db() as conn:
        conn.execute("BEGIN IMMEDIATE")
        club, role, error = _club_require(conn, club_id, username, officer=True)
        if error:
            return error
        # Beta 108 (300#111): teto de eventos futuros por clube (antes
        # acumulava sem limite; o payload só mostra os próximos 5).
        # Conta em Python: starts_at corrompido ('lixo') vence a
        # comparação de texto e contaria como futuro para sempre.
        now_text = _club_now_text()
        future_events = sum(
            1 for row in conn.execute(
                "SELECT starts_at FROM club_calendar_events WHERE club_id = ? "
                "AND starts_at >= ?", (club_id, now_text)).fetchall()
            if _club_parse_text(row['starts_at']) is not None)
        if future_events >= CLUB_FUTURE_EVENTS_LIMIT:
            return jsonify({"error": "Este clube já tem muitos eventos futuros agendados."}), 409
        cursor = conn.cursor()
        cursor.execute(
            "INSERT INTO club_calendar_events (club_id, title, starts_at, created_by) VALUES (?, ?, ?, ?)",
            (club_id, title, starts_at, username))
        event_id = cursor.lastrowid
        _club_daily_xp(conn, club_id, 'event')  # Beta 72: +5 XP só 1x/dia
        _club_event(conn, club_id, username, 'event', title)
        # Ciclo 3 (Fase C): evento criado + estado p/ patch local.
        _event = _club_event_dict(conn, event_id, username)
        _state = _club_action_state(conn, club_id)
    return jsonify({"success": True, "event_id": event_id,
                    "event": _event, **_state})

@social_bp.route('/clubs/<int:club_id>/events/<int:event_id>/rsvp', methods=['POST'])
@rate_limit(max_requests=CLUB_EVENT_RSVP_RATE_LIMIT, window_seconds=SOCIAL_RATE_WINDOW_SECONDS)
def clubs_event_rsvp(club_id, event_id):
    """Confirma ou cancela presenca num evento do clube. Acesso: membro do clube."""
    if not _id_in_range(event_id):
        return jsonify({"error": "Evento não encontrado."}), 404
    data = _json_dict(request.get_json(silent=True))  # Beta 96: corpo nao-objeto nao e 500
    username = session.get('username') or ''
    if not username:
        return jsonify({"error": "Não autenticado."}), 401
    with get_db() as conn:
        conn.execute("BEGIN IMMEDIATE")  # Beta 72: trava como os demais POSTs
        club, role, error = _club_require(conn, club_id, username)
        if error:
            return error
        event = conn.execute(
                "SELECT starts_at FROM club_calendar_events WHERE id = ? AND club_id = ?",
                (event_id, club_id)).fetchone()
        if not event:
            return jsonify({"error": "Evento não encontrado."}), 404
        # Tipo errado é 400 antes de qualquer escrita — antes "true"/1/
        # null caíam no ramo de cancelar e apagavam o RSVP existente.
        if not isinstance(data.get('going'), bool):
            return jsonify({"error": "Dados inválidos."}), 400
        # Beta 116 (S7): starts_at é parseado (decodificando BLOB) e
        # precisa ser futuro — texto lixo ('zzz') vencia a comparação
        # SQL e aceitava RSVP em evento que nunca acontece.
        if data.get('going') is True:
            starts = _club_parse_text(_as_text(event['starts_at']))
            if starts is None or starts < _utcnow_naive():
                return jsonify({"error": "Este evento já passou."}), 400  # Beta 99 (300#111)
        if data.get('going') is not True:  # Beta 95: só True confirma presença
            conn.execute(
                "DELETE FROM club_event_rsvps WHERE event_id = ? AND CAST(username AS TEXT) = CAST(? AS TEXT)",
                (event_id, username))
            going = False
        else:
            # Beta 125: linha existente com status BLOB/outro valor era
            # mantida e o POST respondia sucesso sem confirmar presenca.
            _rsvp_updated = conn.execute(
                "UPDATE club_event_rsvps SET status = 'going' "
                "WHERE event_id = ? AND CAST(username AS TEXT) = CAST(? AS TEXT)",
                (event_id, username))
            if _rsvp_updated.rowcount < 1:
                conn.execute(
                    "INSERT INTO club_event_rsvps (event_id, username, status) VALUES (?, ?, 'going')",
                    (event_id, username))
            going = True
        # Ciclo 3 (Fase C): contagem/nomes p/ patch local.
        _event = _club_event_dict(conn, event_id, username)
    return jsonify({"success": True, "going": going,
                    "event_id": event_id,
                    "going_count": _event['going_count'] if _event else 0,
                    "i_am_going": going,
                    "going_details":
                        _event['going_details'] if _event else [],
                    "event": _event})


@social_bp.route('/clubs/<int:club_id>/tournaments', methods=['POST'])
@rate_limit(max_requests=CLUB_TOURNAMENT_CREATE_RATE_LIMIT, window_seconds=SOCIAL_RATE_WINDOW_SECONDS)
def clubs_create_tournament(club_id):
    """Torneio interno: partidas entre membros no período viram tabela. Acesso: lideranca do clube (lider, vice ou colider)."""
    import datetime
    data = _json_dict(request.get_json(silent=True))  # Beta 96: corpo nao-objeto nao e 500
    username = session.get('username') or ''
    name = _text_field(data.get('name') or '').strip()[:CLUB_TOURNAMENT_NAME_MAX_CHARS]  # Beta 98: não-texto vira '' e cai no 400 abaixo
    days = parse_bounded_integer(data.get('days', CLUB_TOURNAMENT_DAYS_DEFAULT), CLUB_TOURNAMENT_DAYS_MIN, CLUB_TOURNAMENT_DAYS_MAX)
    if not username or not name or days is None:
        return jsonify({"error": "Torneio inválido."}), 400
    if _message_has_unsafe_chars(name):  # Ciclo 11 (P3)
        return jsonify({"error": "Torneio inválido."}), 400
    now = _utcnow_naive()
    with get_db() as conn:
        conn.execute("BEGIN IMMEDIATE")
        club, role, error = _club_require(conn, club_id, username, officer=True)
        if error:
            return error
        # Beta 108 (300#112): encerra os vencidos e limita os ativos —
        # antes dava para empilhar torneios abertos sem teto e nenhum
        # virava 'finished'.
        _club_finish_expired_tournaments(conn, club_id, now)
        active_tournaments = conn.execute(
            "SELECT COUNT(*) AS n FROM club_tournaments WHERE club_id = ? "
            "AND CAST(status AS TEXT) = 'open'", (club_id,)).fetchone()['n']
        if _safe_int(active_tournaments) >= CLUB_ACTIVE_TOURNAMENTS_LIMIT:
            return jsonify({"error": "Este clube já tem torneios ativos demais. Aguarde um encerrar."}), 409
        cursor = conn.cursor()
        cursor.execute(
            "INSERT INTO club_tournaments (club_id, name, starts_at, ends_at, created_by) "
            "VALUES (?, ?, ?, ?, ?)",
            (club_id, name, now.strftime('%Y-%m-%d %H:%M:%S'),
             (now + datetime.timedelta(days=days)).strftime('%Y-%m-%d %H:%M:%S'), username))
        tournament_id = cursor.lastrowid
        _club_daily_xp(conn, club_id, 'tournament')  # Beta 72: +5 XP só 1x/dia
        _club_event(conn, club_id, username, 'tournament', name)
        # Ciclo 3 (Fase C): torneio criado + estado p/ patch local.
        _tournament = _club_tournament_dict(conn, tournament_id)
        _state = _club_action_state(conn, club_id)
    return jsonify({"success": True, "tournament_id": tournament_id,
                    "tournament": _tournament, **_state})


@social_bp.route('/clubs/<int:club_id>/export.csv', methods=['GET'])
@rate_limit(max_requests=CLUB_EXPORT_RATE_LIMIT, window_seconds=SOCIAL_RATE_WINDOW_SECONDS)
def clubs_export_members(club_id):
    """Exportar membros em CSV (só membros do clube). Acesso: membro do clube."""
    from flask import Response
    username = session.get('username') or ''
    if not username:
        return jsonify({"error": "Não autenticado."}), 401
    with get_db() as conn:
        club, role, error = _club_require(conn, club_id, username)
        if error:
            return error
        rows = conn.execute(f"""
            SELECT cm.username, cm.role, cm.nickname, cm.title,
                   COALESCE(u.rating, {CLUB_RATING_FALLBACK}) AS rating, cm.joined_at
            FROM club_members cm JOIN users u ON CAST(u.username AS TEXT) = CAST(cm.username AS TEXT)
            WHERE cm.club_id = ? ORDER BY COALESCE(CAST(u.rating AS INTEGER), {CLUB_RATING_FALLBACK}) DESC
            LIMIT {CLUB_EXPORT_ROWS_SQL_LIMIT}
        """, (club_id,)).fetchall()  # Beta 88/118; Beta 124: gemea deduplicada abaixo, teto final 5000
    # Beta 72: CSV com quoting do módulo csv e prefixo ' em célula que
    # começa com = + - @ tab/CR (injeção de fórmula em planilha).
    buffer = io.StringIO()
    writer = csv.writer(buffer)
    writer.writerow(['username', 'role', 'nickname', 'title', 'rating', 'joined_at'])
    _seen_csv = set()
    rows = [r for r in rows if not (_as_text(r['username']) in _seen_csv or _seen_csv.add(_as_text(r['username'])))][:CLUB_EXPORT_ROWS_MAX]
    for r in rows:
        cells = []
        for key in ('username', 'role', 'nickname', 'title', 'rating', 'joined_at'):
            # Beta 88: rating em texto podre sai como o padrão 400, como nos payloads
            value = str(_safe_int(r[key], CLUB_RATING_FALLBACK)) if key == 'rating' else _as_text(r[key])  # Beta 94: BLOB saía como "b'...'" na célula
            if value.lstrip()[:1] in ('=', '+', '-', '@', '\t', '\r'):  # Beta 96: espaco antes da formula
                value = "'" + value
            cells.append(value)
        writer.writerow(cells)
    return Response(buffer.getvalue(), mimetype='text/csv', headers={'Content-Disposition': 'attachment; filename=club-members.csv'})  # Beta 96


# --- Guerras de clubes ---
@social_bp.route('/clubs/<int:club_id>/wars', methods=['POST'])
@rate_limit(max_requests=CLUB_WAR_DECLARE_RATE_LIMIT, window_seconds=SOCIAL_RATE_WINDOW_SECONDS)
def clubs_declare_war(club_id):
    """Declarar guerra/amistoso: liderança desafia, liderança rival responde. Acesso: lideranca do clube que declara (lider, vice ou colider)."""
    data = _json_dict(request.get_json(silent=True))  # Beta 96: corpo nao-objeto nao e 500
    username = session.get('username') or ''
    opponent_id = parse_bounded_integer(data.get('opponent_club_id'), 1, 2_147_483_647)
    duration = parse_bounded_integer(data.get('duration_hours', CLUB_WAR_DURATION_DEFAULT_HOURS), 1, CLUB_WAR_DURATION_MAX_HOURS)
    # Beta 131 (500#310): friendly nao-bool ('true'/1) era lido como
    # guerra de verdade em silencio — tipo errado e 400. Ausente
    # segue valendo guerra (padrao do cliente antigo).
    if 'friendly' in data and not isinstance(data.get('friendly'), bool):
        return jsonify({"error": "Guerra inválida."}), 400
    friendly = 1 if data.get('friendly') is True else 0
    if not username or opponent_id is None or duration is None or opponent_id == club_id:
        return jsonify({"error": "Guerra inválida."}), 400
    with get_db() as conn:
        conn.execute("BEGIN IMMEDIATE")
        club, role, error = _club_require(conn, club_id, username, officer=True)
        if error:
            return error
        opponent = conn.execute("SELECT id, name FROM clubs WHERE id = ?", (opponent_id,)).fetchone()
        if not opponent:
            return jsonify({"error": "Clube adversário não encontrado."}), 404
        # Beta 72: sincronizar/expirar antes de decidir (pendente vencida
        # não bloqueia, ativa vencida encerra e libera os clubes).
        _club_sync_club_wars(conn, (club_id, opponent_id))
        # Beta 72/78: guerra pendente OU ativa ocupa os dois clubes. Antes a
        # pendente só ocupava quem declarou — a vítima aceitava duas guerras
        # ao mesmo tempo (reproduzido: B em 2 guerras ativas). Agora vale o
        # invariante um clube = uma guerra pendente/ativa.
        busy = conn.execute("""
            SELECT id FROM club_wars WHERE
              CAST(status AS TEXT) IN ('pending', 'active')
              AND (CAST(club_a AS INTEGER) IN (?, ?) OR CAST(club_b AS INTEGER) IN (?, ?))
            LIMIT 1
        """, (club_id, opponent_id, club_id, opponent_id)).fetchone()
        if busy:
            return jsonify({"error": "Um dos clubes já tem guerra pendente ou ativa."}), 409
        # Beta 72: cooldown de 1h entre o mesmo par de clubes (farm de
        # troféu/XP declarando de novo logo após encerrar).
        # Beta 120: recusada/expirada também entram (com finished_at
        # gravado na transição) — antes redeclarar logo após a recusa
        # era spam infinito contra o clube que recusou. Mesmo 1h das
        # encerradas, sem mudar a regra além de fechar o furo.
        recent = conn.execute(f"""
            SELECT id FROM club_wars
            WHERE CAST(status AS TEXT) IN ('finished', 'cancelled', 'declined', 'expired') AND finished_at IS NOT NULL
              AND CAST(finished_at AS TEXT) BETWEEN datetime('now', '-{CLUB_WAR_PAIR_COOLDOWN_HOURS} hour')
                  AND datetime('now', '+{CLUB_WAR_COOLDOWN_FUTURE_TOLERANCE_MINUTES} minutes')  -- Beta 116 (S8): futuro não bloqueia para sempre
              AND ((CAST(club_a AS INTEGER) = ? AND CAST(club_b AS INTEGER) = ?) OR (CAST(club_a AS INTEGER) = ? AND CAST(club_b AS INTEGER) = ?))
            LIMIT 1
        """, (club_id, opponent_id, opponent_id, club_id)).fetchone()
        if recent:
            return jsonify({"error": "Aguarde 1 hora para declarar outra guerra contra este clube."}), 409
        cursor = conn.cursor()
        cursor.execute(
            "INSERT INTO club_wars (club_a, club_b, friendly, duration_hours, created_by) "
            "VALUES (?, ?, ?, ?, ?)",
            (club_id, opponent_id, friendly, duration, username))
        war_id = cursor.lastrowid
        _club_event(conn, club_id, username, 'war_declared', opponent['name'])
        _club_event(conn, opponent_id, username, 'war_received', club['name'])
        # Ciclo 3 (Fase C): guerra atual p/ patch local.
        _patch = _club_war_action_patch(conn, club_id, war_id, viewer=username)
    return jsonify({"success": True, "war_id": war_id, **_patch})


@social_bp.route('/clubs/<int:club_id>/wars/<int:war_id>/respond', methods=['POST'])
@rate_limit(max_requests=CLUB_WAR_RESPOND_RATE_LIMIT, window_seconds=SOCIAL_RATE_WINDOW_SECONDS)
def clubs_respond_war(club_id, war_id):
    """Aceitar/recusar guerra: só a liderança do clube desafiado. Acesso: lideranca do clube desafiado (lider, vice ou colider)."""
    if not _id_in_range(war_id):
        return jsonify({"error": "Guerra não encontrada ou já respondida."}), 404
    import datetime
    data = _json_dict(request.get_json(silent=True))  # Beta 96: corpo nao-objeto nao e 500
    username = session.get('username') or ''
    accept = data.get('accept')
    if not isinstance(accept, bool):  # Beta 95: 'true'/1/ausente não vira recusa destrutiva
        return jsonify({"error": "Resposta inválida."}), 400
    if not username:
        return jsonify({"error": "Não autenticado."}), 401
    with get_db() as conn:
        conn.execute("BEGIN IMMEDIATE")
        club, role, error = _club_require(conn, club_id, username, officer=True)
        if error:
            return error
        # Beta 72: pendente com mais de 48h expira aqui e não é aceitável.
        _club_sync_club_wars(conn, (club_id,))
        war = conn.execute(
            f"SELECT {_CLUB_WAR_ROW_COLUMNS} FROM club_wars WHERE id = ? AND CAST(club_b AS INTEGER) = ? AND CAST(status AS TEXT) = 'pending'",
            (war_id, club_id)).fetchone()
        if not war:
            return jsonify({"error": "Guerra não encontrada ou já respondida."}), 404
        if not accept:
            # Beta 120: finished_at na recusa alimenta o cooldown do par.
            claimed = conn.execute(
                "UPDATE club_wars SET status = 'declined', "
                "finished_at = CURRENT_TIMESTAMP "
                "WHERE id = ? AND CAST(status AS TEXT) = 'pending'",
                (war_id,))
            if claimed.rowcount != 1:
                return jsonify({"error": "Guerra já respondida."}), 409
            _club_event(conn, _safe_int(war['club_a']), username, 'war_declined', club['name'])  # Beta 121
            # Ciclo 3 (Fase C): historico local, sem recarregar.
            return jsonify({"success": True, "accepted": False,
                            "war_id": war_id,
                            **_club_war_action_patch(conn, club_id,
                                                     war_id,
                                                     viewer=username)})
        # Beta 78: reconfere a ocupação dos dois clubes antes de ativar —
        # com o declare corrigido isto é defesa em profundidade, mas cobre
        # pendentes antigas criadas antes da correção (duas pendentes para o
        # mesmo clube: aceitar a segunda é recusado).
        _club_sync_club_wars(conn, (_safe_int(war['club_a']), _safe_int(war['club_b'])))  # Beta 121
        busy = conn.execute("""
            SELECT id FROM club_wars WHERE id != ? AND CAST(status AS TEXT) IN ('pending', 'active')
              AND (CAST(club_a AS INTEGER) IN (?, ?) OR CAST(club_b AS INTEGER) IN (?, ?))
            LIMIT 1
        """, (war_id, _safe_int(war['club_a']), _safe_int(war['club_b']), _safe_int(war['club_a']), _safe_int(war['club_b']))).fetchone()  # Beta 121
        if busy:
            return jsonify({"error": "Um dos clubes já tem guerra pendente ou ativa."}), 409
        now = _utcnow_naive()
        # Beta 89: duration_hours corrompida (texto/infinito) derrubava o
        # aceite com 500 e a guerra nunca começava. Saneia com a mesma
        # faixa do declare (1–168h, padrão 24h).
        war_hours = min(CLUB_WAR_DURATION_MAX_HOURS, max(1, _safe_int(war['duration_hours'], CLUB_WAR_DURATION_DEFAULT_HOURS)))
        claimed = conn.execute(
            "UPDATE club_wars SET status = 'active', starts_at = ?, ends_at = ? "
            "WHERE id = ? AND CAST(status AS TEXT) = 'pending'",
            (now.strftime('%Y-%m-%d %H:%M:%S'),
             (now + datetime.timedelta(hours=war_hours)).strftime('%Y-%m-%d %H:%M:%S'),
             war_id))
        if claimed.rowcount != 1:
            return jsonify({"error": "Guerra já respondida."}), 409
        # Elenco congelado no aceite: quem entra depois não pontua nesta guerra.
        # Beta 72: membro dos dois clubes sai dos dois elencos (não joga
        # contra si mesmo) e banido do clube não entra no elenco.
        # Beta 131 (500#313): elenco so com conta existente (JOIN
        # users com CAST — membro fantasma/sem conta nao entra) e
        # username normalizado (gemea TEXT+BLOB nao duplica).
        conn.execute("""
            INSERT OR IGNORE INTO club_war_members (war_id, club_id, username)
            SELECT DISTINCT ?, cm.club_id, CAST(cm.username AS TEXT)
            FROM club_members cm
            JOIN users u ON CAST(u.username AS TEXT) = CAST(cm.username AS TEXT)
            WHERE cm.club_id IN (?, ?)
              AND NOT EXISTS (SELECT 1 FROM club_members other
                              WHERE CAST(other.username AS TEXT) = CAST(cm.username AS TEXT)
                                AND other.club_id IN (?, ?)
                                AND other.club_id != cm.club_id)
              AND NOT EXISTS (SELECT 1 FROM club_bans bn
                              WHERE bn.club_id = cm.club_id
                                AND CAST(bn.username AS TEXT) = CAST(cm.username AS TEXT))
        """, (war_id, _safe_int(war['club_a']), _safe_int(war['club_b']), _safe_int(war['club_a']), _safe_int(war['club_b'])))  # Beta 121
        for roster_club in (_safe_int(war['club_a']), _safe_int(war['club_b'])):
            _club_event(conn, roster_club, username, 'war_started')
        _patch = _club_war_action_patch(conn, club_id, war_id, viewer=username)  # Fase C
    return jsonify({"success": True, "accepted": True,
                    "war_id": war_id, **_patch})


@social_bp.route('/clubs/<int:club_id>/wars/<int:war_id>/cancel', methods=['POST'])
@rate_limit(max_requests=CLUB_WAR_CANCEL_RATE_LIMIT, window_seconds=SOCIAL_RATE_WINDOW_SECONDS)
def clubs_cancel_war(club_id, war_id):
    """Cancela guerra pendente ainda nao aceita. Acesso: lideranca do clube (lider, vice ou
    colider).
    """
    if not _id_in_range(war_id):
        return jsonify({"error": "Guerra pendente não encontrada."}), 404
    username = session.get('username') or ''
    if not username:
        return jsonify({"error": "Não autenticado."}), 401
    with get_db() as conn:
        conn.execute("BEGIN IMMEDIATE")
        club, role, error = _club_require(conn, club_id, username, officer=True)
        if error:
            return error
        _club_sync_club_wars(conn, (club_id,))  # Beta 72: expirar antes
        # Beta 120: finished_at também no cancelamento da pendente —
        # 'cancelled' já estava no cooldown, mas sem a data ele nunca
        # valia para este caminho (declarar/cancelar/redeclarar).
        claimed = conn.execute(
            "UPDATE club_wars SET status = 'cancelled', "
            "finished_at = CURRENT_TIMESTAMP "
            "WHERE id = ? AND CAST(club_a AS INTEGER) = ? AND CAST(status AS TEXT) = 'pending'",
            (war_id, club_id))
        if claimed.rowcount != 1:
            return jsonify({"error": "Guerra pendente não encontrada."}), 404
        _patch = _club_war_action_patch(conn, club_id, war_id, viewer=username)  # Fase C
    return jsonify({"success": True, "war_id": war_id, **_patch})


@social_bp.route('/clubs/<int:club_id>/wars/<int:war_id>/surrender', methods=['POST'])
@rate_limit(max_requests=CLUB_WAR_SURRENDER_RATE_LIMIT, window_seconds=SOCIAL_RATE_WINDOW_SECONDS)
def clubs_surrender_war(club_id, war_id):
    """Render-se: encerra a guerra com vitória do outro clube. Acesso: lider ou vice-lider do clube que se rende."""
    if not _id_in_range(war_id):
        return jsonify({"error": "Guerra ativa não encontrada."}), 404
    username = session.get('username') or ''
    if not username:
        return jsonify({"error": "Não autenticado."}), 401
    with get_db() as conn:
        conn.execute("BEGIN IMMEDIATE")
        club, role, error = _club_require(conn, club_id, username, officer=True)
        if error:
            return error
        # Beta 72: render a guerra é só líder/vice, não colíder.
        if role not in ('leader', 'vice'):
            return jsonify({"error": "Somente líder ou vice-líder rende o clube."}), 403
        war = conn.execute(
            f"SELECT {_CLUB_WAR_ROW_COLUMNS} FROM club_wars WHERE id = ? AND CAST(status AS TEXT) = 'active' AND (CAST(club_a AS INTEGER) = ? OR CAST(club_b AS INTEGER) = ?)",
            (war_id, club_id, club_id)).fetchone()
        if not war:
            return jsonify({"error": "Guerra ativa não encontrada."}), 404
        _club_sync_war(conn, war)
        war = conn.execute(f"SELECT {_CLUB_WAR_ROW_COLUMNS} FROM club_wars WHERE id = ?", (war_id,)).fetchone()
        if _as_text(war['status']) != 'active':  # Beta 102
            return jsonify({"error": "Guerra já encerrada."}), 409
        winner = _safe_int(war['club_b']) if _safe_int(war['club_a']) == club_id else _safe_int(war['club_a'])  # Beta 121: BLOB invertia o vencedor
        if not _club_finish_war(conn, war, winner):
            return jsonify({"error": "Guerra já encerrada."}), 409
        _club_event(conn, club_id, username, 'war_surrender')
        # Beta 87 (B4): guerra rendida sem partidas pontuadas vira
        # 'cancelled' com winner NULL no banco — a resposta devolvia o
        # rival como vencedor mesmo assim. Relê e responde o real.
        finished_war = conn.execute("SELECT status, winner_club_id FROM club_wars WHERE id = ?", (war_id,)).fetchone()
        # Ciclo 3 (Fase C): historico + trofeus/XP p/ patch local.
        _patch = _club_war_action_patch(conn, club_id, war_id, viewer=username)
    return jsonify({"success": True,
                    "winner_club_id": finished_war['winner_club_id'] if finished_war and _as_text(finished_war['status']) == 'finished' else None,  # Beta 102
                    "war_status": _as_text(finished_war['status']) if finished_war else None,  # Beta 102
                    "war_id": war_id, **_patch})


@social_bp.route('/clubs/<int:club_id>/wars/<int:war_id>/message', methods=['POST'])
@rate_limit(max_requests=CLUB_WAR_MESSAGE_RATE_LIMIT, window_seconds=SOCIAL_RATE_WINDOW_SECONDS)
def clubs_war_message(club_id, war_id):
    """Chat entre os dois clubes durante a guerra. Acesso: membro nao silenciado de um dos dois clubes da guerra."""
    if not _id_in_range(war_id):
        return jsonify({"error": "Guerra não encontrada."}), 404
    data = _json_dict(request.get_json(silent=True))  # Beta 96: corpo nao-objeto nao e 500
    username = session.get('username') or ''
    # Beta 98: conteúdo não-texto é recusado (antes gravava a repr no chat da guerra).
    if 'content' in data and not isinstance(data.get('content'), str):
        return jsonify({"error": "Mensagem inválida."}), 400
    content = _text_field(data.get('content') or '').strip()
    # Ciclo 6: adesivo na guerra, espelhando clubs_message. Parse
    # antes da transacao (so formato, nao revela posse): sticker +
    # texto juntos e token digitado sao 400, como nos outros canais.
    _sticker_req = 'sticker' in data
    if _sticker_req and content:
        return jsonify({"error": "Adesivo inválido."}), 400
    if is_reserved_sticker_text(content):
        return jsonify({"error": "Mensagem inválida."}), 400
    if len(content) > CLUB_WAR_MESSAGE_MAX_CHARS:  # Beta 129 (500#273)
        return jsonify({"error": "Mensagem inválida."}), 400
    if _message_has_unsafe_chars(content):  # Beta 131 (500#234)
        return jsonify({"error": "Mensagem inválida."}), 400
    if not username or (not content and not _sticker_req):
        return jsonify({"error": "Mensagem inválida."}), 400
    with get_db() as conn:
        conn.execute("BEGIN IMMEDIATE")  # Beta 72: trava como os demais POSTs
        club, role, error = _club_require(conn, club_id, username)
        if error:
            return error
        # Beta 72: silenciado no clube também não fala no chat da guerra.
        member = conn.execute(
            "SELECT muted_until FROM club_members WHERE club_id = ? AND CAST(username AS TEXT) = CAST(? AS TEXT)",
            (club_id, username)).fetchone()
        if _club_is_muted(member):  # Beta 92
            return jsonify({"error": "Você está silenciado neste clube por enquanto."}), 403
        if _mod_restriction(conn, username, ('chat',)):
            return jsonify({"error": _mod_restriction_error(None),
                            "error_code": "moderation_restricted"}), 403
        # Beta 133 (500#319): chat da guerra e dos elencos durante a
        # guerra ativa — membro fora do elenco e guerra ainda pendente
        # nao postam (antes qualquer membro postava ate no pending).
        war = conn.execute(
            "SELECT id FROM club_wars WHERE id = ? AND CAST(status AS TEXT) = 'active' "
            "AND (CAST(club_a AS INTEGER) = ? OR CAST(club_b AS INTEGER) = ?) "
            "AND EXISTS (SELECT 1 FROM club_war_members wm "
            "WHERE CAST(wm.war_id AS INTEGER) = ? AND CAST(wm.club_id AS INTEGER) = ? "
            "AND CAST(wm.username AS TEXT) = CAST(? AS TEXT))",
            (war_id, club_id, club_id, war_id, club_id, username)).fetchone()
        if not war:
            return jsonify({"error": "Guerra não encontrada."}), 404
        # Ciclo 6: posse so DEPOIS de membro/mute/elenco-guerra-ativa,
        # dentro do BEGIN IMMEDIATE — sem oraculo (quem nao poderia
        # mandar texto recebe os mesmos 403/404 de sempre, com ou
        # sem o item). O token nasce no servidor (resolve_sticker);
        # rate limit da rota (30/min) e o mesmo balde do texto.
        if _sticker_req:
            content, _sticker_err = resolve_sticker(conn, username, data)
            if _sticker_err:
                return jsonify({"error": _sticker_err[0]}), _sticker_err[1]
        _cursor = conn.execute(
            "INSERT INTO club_war_messages (war_id, club_id, sender, content) VALUES (?, ?, ?, ?)",
            (war_id, club_id, username, content))
        # Ciclo 3 (Fase C): mensagem completa p/ append local.
        _row = conn.execute(
            "SELECT sender, club_id, content, created_at "
            "FROM club_war_messages WHERE id = ?",
            (_cursor.lastrowid,)).fetchone()
        _ids = player_identities(conn, [_row['sender']]) if _row else {}
        _message = ({'sender': _as_text(_row['sender']),
                     'sender_display_name':
                         display_name_of(_ids, _row['sender']),
                     'sender_name_effect':
                         name_effect_of(_ids, _row['sender']),
                     'club_id': _row['club_id'],
                     'content': _as_text(_row['content']),
                     'created_at': _as_text(_row['created_at'])}
                    if _row else None)
    return jsonify({"success": True, "war_id": war_id,
                    "message": _message})
