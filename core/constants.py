import os

# Calibração contra bots desligada (decisão do dono do projeto).
CALIBRATION_ENABLED = False

BOT_SEALS = {
    'C': 'Capivarão', 'P': 'Pirata', 'M': 'Marinheiro', 'G': 'Governador',
    'I': 'Imperador', 'NM': 'Pedro', 'FM': 'Dill', 'IM': 'Erick',
    'GM': 'Anonimus', 'SP': 'Camargo', 'ST': 'Fish', 'RF': 'Rafachess'
}

SHOP_ITEMS = {
    'frame_oak': 60, 'frame_bronze': 80, 'frame_steel': 100, 'frame_marble': 130,
    'frame_royal': 160, 'frame_ruby': 200, 'frame_emerald': 240, 'frame_sapphire': 280,
    'frame_obsidian': 340, 'frame_crown': 400, 'banner_pawn': 20, 'banner_knight': 50,
    'banner_bishop': 80, 'banner_rook': 130, 'banner_queen': 180, 'banner_king': 220,
    'banner_check': 280, 'banner_mate': 320, 'banner_knights': 380, 'banner_grandmaster': 450,
    'skin_emerald': 120, 'skin_ice': 160, 'skin_sunset': 200,
    'skin_wood': 140, 'skin_candy': 180, 'skin_neon': 240, 'skin_pixel': 260, 'skin_gold': 300,
}

# Ritmos de jogo aceitos pelo servidor: "inicial,incremento" (segundos) -> (inicial, incremento).
# Fonte única: criação de partida, fila rankeada, desafios, clubes e restauração leem esta tabela.
# Para liberar um ritmo novo, acrescente aqui e o botão/opção correspondente em index.html.
TIME_CONTROLS = {
    '60,0': (60, 0), '60,1': (60, 1), '120,0': (120, 0), '120,1': (120, 1),
    '180,0': (180, 0), '180,2': (180, 2), '300,0': (300, 0),
    '600,0': (600, 0), '600,3': (600, 3), '600,5': (600, 5),
    '900,10': (900, 10), '1800,0': (1800, 0), '1800,30': (1800, 30),
}
DEFAULT_TIME_CONTROL = '180,2'

# Itens EXCLUSIVOS de missão (não aparecem para compra): item -> (nome, id da missão, raridade).
# Mais rara = missão mais difícil. O item é entregue ao resgatar a missão.
MISSION_ITEMS = {
    'skin_capy': ('Capivaras Reais', 31, 'Comum'),
    'skin_meme': ('Memes', 32, 'Rara'),
    'skin_galaxy': ('Galáxia', 33, 'Épica'),
    'skin_magma': ('Magma', 34, 'Lendária'),
    'skin_prism': ('Prisma', 35, 'Mítica'),
    'banner_capyking': ('Capivara Rei', 36, 'Comum'),
    'banner_memes': ('Mural de Memes', 37, 'Rara'),
    'banner_galaxy': ('Galáxia', 38, 'Épica'),
    'banner_lava': ('Trono de Lava', 39, 'Lendária'),
    'banner_divine': ('Capivara Divina', 40, 'Mítica'),
    # ITENS_MISSAO_FIM
}
MISSION_ITEM_BY_MISSION = {_mid: _item for _item, (_n, _mid, _r) in MISSION_ITEMS.items()}

PROMO_CODES = {
    'capybara123': {
        'type': 'coins',
        'amount': 100,
        'max_global_uses': 40,
        'admin_only': False,
        'description': '+100 Camarcoins de Bônus da Capivara'
    },
    'papainoel2025': {
        'type': 'coins',
        'amount': 1000,
        'max_global_uses': 4,
        'admin_only': False,
        'description': '+1000 Moedas e Selo Especial de Natal'
    },
}

# Código de liberação total (catálogo + 2000 moedas), de uso único. Vem só da variável de ambiente
# ADM_PROMO_CODE (Render), nunca do código-fonte. Não concede privilégio de administrador.
_ADM_PROMO_CODE = os.environ.get('ADM_PROMO_CODE', '').strip().lower()
if _ADM_PROMO_CODE and _ADM_PROMO_CODE not in PROMO_CODES:
    PROMO_CODES[_ADM_PROMO_CODE] = {
        'type': 'unlock_all',
        'max_global_uses': 1,
        'set_coins': 2000,
        'description': 'Desbloqueia todo o catálogo da loja para uma única conta'
    }

CLAN_BADGES = {
    1: {"name": "Capivara Dourada", "icon": "🛡️"},
    2: {"name": "Lâminas Cruzadas", "icon": "⚔️"},
    3: {"name": "Coroa Real", "icon": "👑"},
    4: {"name": "Fortaleza de Pedra", "icon": "🏰"},
    5: {"name": "Águia Estrategista", "icon": "🦅"},
    6: {"name": "Lobo das Sombras", "icon": "🐺"},
    7: {"name": "Dragão Lendário", "icon": "🐉"},
    8: {"name": "Relâmpago Tático", "icon": "⚡"},
    9: {"name": "Diamante Mestre", "icon": "💎"},
    10: {"name": "Leão Imperial", "icon": "🦁"}
}

CLASSIC_LEGENDS = [
    "Mágnus Carlão", "Hikaru Nakamurão", "Fabão Caruano", "Arjun Erigaizinho", "Gukesito Domaraju", "Pragga Nandinha",
    "Nodirbeque Abdusatão", "Aliresa Firuzinha", "Ian Nepomnicho", "Uei Ií", "Anish Girão", "Wesley Sozinho",
    "Levão Aronião", "Maxime Vaquê-Lagrava", "Dingue Lirão", "Vladimir Crâmnico", "Garry Casparrão", "Anatoli Carpão",
    "Capivarablanca", "Mikhail Talvez", "Bobby Pescador", "Judite Pólgara", "Ou Ifã", "Konerú Humpinha",
    "Ju Uenjun", "Alexandra Gorriachinha", "Katerina Lagoa", "Tan Chongüi", "Nana Zagnidinha", "Pia Cramlinha",
]
OLD_CLASSIC_LEGENDS = [
    "Magnus Carlsen", "Hikaru Nakamura", "Fabiano Caruana", "Arjun Erigaisi", "Gukesh Dommaraju", "R Praggnanandhaa",
    "Nodirbek Abdusattorov", "Alireza Firouzja", "Ian Nepomniachtchi", "Wei Yi", "Anish Giri", "Wesley So",
    "Levon Aronian", "Maxime Vachier-Lagrave", "Ding Liren", "Vladimir Kramnik", "Garry Kasparov", "Anatoly Karpov",
    "José Raúl Capablanca", "Mikhail Tal", "Bobby Fischer", "Judit Polgar", "Hou Yifan", "Koneru Humpy",
    "Ju Wenjun", "Aleksandra Goryachkina", "Kateryna Lagno", "Tan Zhongyi", "Nana Dzagnidze", "Pia Cramling",
]

CLASSIC_OFFICIAL_BOTS = [
    ("Capivarão", 500), ("Pirata", 1000), ("Marinheiro", 1500), ("Governador", 2100), ("Imperador", 2150),
    ("Pedro", 2300), ("Dill", 2400), ("Erick", 2500), ("Anonimus", 2700), ("Camargo", 2850), ("Fish", 3000),
]

# Original parodies inspired by public chess personalities; these are not real-player
# accounts and are intentionally excluded from the five calibration opponents.
CLASSIC_BONUS_BOTS = [
    ("Guilhermão do Grau", 1750),
    ("Kri-Kri do Tabuleiro", 2500),
    ("Supi Supimpa", 2600),
    ("Leitão de Ataque", 2500),
    ("Fier Relâmpago", 2450),
    ("Molina Veloz", 2300),
    ("Lucas Mitológico", 2400),
    ("Alien de Gotham", 2500),
    ("Júlia Alvoredo", 2350),
    ("Dama Safira", 2200),
    ("Rainha do Brasil", 2250),
]
CLASSIC_BOT_NUMBER_MAX = 700 + len(CLASSIC_BONUS_BOTS)

CLASSIC_FIRST_NAMES = {
    "pt": ["Ana", "Beatriz", "Camila", "Diego", "Eduardo", "Fernanda", "Gabriel", "Helena", "Igor", "Julia"],
    "en": ["Ava", "Emily", "Grace", "Henry", "Jack", "Liam", "Mia", "Noah", "Olivia", "William"],
    "es": ["Ana", "Carlos", "Carmen", "Diego", "Elena", "Javier", "Lucía", "Mateo", "Sofía", "Valentina"],
    "fr": ["Amélie", "Antoine", "Camille", "Chloé", "Émile", "Hugo", "Juliette", "Léa", "Louis", "Manon"],
    "ru": ["Aleksandr", "Mikhail", "Ivan", "Dmitry", "Daniil", "Anna", "Maria", "Elena", "Daria", "Sofia"],
    "de": ["Lukas", "Leon", "Finn", "Jonas", "Elias", "Mia", "Emma", "Hannah", "Sophia", "Anna"],
    "hi": ["Aarav", "Vihaan", "Vivaan", "Reyansh", "Aditya", "Ananya", "Diya", "Saanvi", "Pari", "Kiara"],
}

CLASSIC_LAST_NAMES = {
    "pt": ["Silva", "Santos", "Oliveira", "Souza", "Costa", "Pereira", "Lima", "Almeida", "Ferreira", "Gomes"],
    "en": ["Smith", "Johnson", "Brown", "Taylor", "Wilson", "Davis", "Clark", "Evans", "Harris", "Martin"],
    "es": ["García", "Rodríguez", "López", "Martínez", "Sánchez", "Pérez", "Gómez", "Díaz", "Torres", "Ruiz"],
    "fr": ["Martin", "Bernard", "Dubois", "Thomas", "Robert", "Richard", "Petit", "Durand", "Leroy", "Moreau"],
    "ru": ["Ivanov", "Smirnov", "Kuznetsov", "Popov", "Sokolov", "Lebedev", "Kozlov", "Novikov", "Morozov", "Petrov"],
    "de": ["Müller", "Schmidt", "Schneider", "Fischer", "Weber", "Meyer", "Wagner", "Becker", "Schulz", "Hoffmann"],
    "hi": ["Sharma", "Verma", "Gupta", "Patel", "Singh", "Kumar", "Rao", "Joshi", "Mishra", "Nair"],
}

CLASSIC_STYLES = ["Tático", "Posicional", "Agressivo", "Defensivo", "Técnico", "Criativo", "Sólido"]
CLASSIC_MODES = {'bullet': 'Bullet', 'blitz': 'Blitz', 'rapid': 'Rapid'}

MISSION_DEFINITIONS = [
    (1, 'Vença sua primeira partida', 1, 10, 'Fácil', 'wins'),
    (2, 'Vença uma partida Blitz', 1, 10, 'Fácil', 'wins_blitz'),
    (3, 'Vença uma partida Bullet', 1, 10, 'Fácil', 'wins_bullet'),
    (4, 'Vença uma partida Rápida', 1, 12, 'Fácil', 'wins_rapid'),
    (5, 'Vença duas partidas', 2, 14, 'Fácil', 'wins'),
    (6, 'Jogue três partidas', 3, 12, 'Fácil', 'games'),
    (7, 'Vença duas partidas com pretas', 2, 18, 'Fácil', 'wins_black'),
    (8, 'Supere seu rating: vença um bot 200+ acima', 1, 35, 'Difícil', 'upset_wins'),
    (9, 'Vença com as brancas', 1, 8, 'Fácil', 'wins_white'),
    (10, 'Vença com as pretas', 1, 8, 'Fácil', 'wins_black'),
    (11, 'Jogue cinco partidas Blitz', 5, 15, 'Média', 'games_blitz'),
    (12, 'Jogue cinco partidas Rápidas', 5, 18, 'Média', 'games_rapid'),
    (13, 'Vença três partidas', 3, 20, 'Média', 'wins'),
    (14, 'Vença cinco partidas', 5, 25, 'Média', 'wins'),
    (15, 'Empate uma partida', 1, 8, 'Fácil', 'draws'),
    (16, 'Vença um bot com rating 1000+', 1, 18, 'Média', 'wins_1000'),
    (17, 'Vença um bot com rating 1500+', 1, 25, 'Média', 'wins_1500'),
    (18, 'Vença três partidas com pretas', 3, 25, 'Média', 'wins_black'),
    (19, 'Vença três partidas com brancas', 3, 25, 'Média', 'wins_white'),
    (20, 'Vença por xeque-mate', 1, 20, 'Média', 'checkmate_wins'),
    (21, 'Vença em até 20 lances seus', 1, 20, 'Média', 'quick_wins'),
    (22, 'Promova um peão em uma partida', 1, 18, 'Média', 'promotion_games'),
    (23, 'Capture cinco ou mais peças em uma partida', 1, 20, 'Média', 'capture_rich_games'),
    (24, 'Faça roque em uma partida', 1, 12, 'Fácil', 'castling_games'),
    (25, 'Dê xeque pelo menos três vezes em uma partida', 1, 18, 'Média', 'check_games'),
    (26, 'Vença um bot com rating 2000+', 1, 35, 'Difícil', 'wins_2000'),
    (27, 'Jogue 25 partidas', 25, 40, 'Difícil', 'games'),
    (28, 'Vença dez partidas', 10, 45, 'Difícil', 'wins'),
    (29, 'Vença uma partida sem capturar peças', 1, 30, 'Difícil', 'no_capture_wins'),
    (30, 'Vença de pretas um bot com rating 2000+', 1, 50, 'Difícil', 'black_wins_2000'),
    # --- missões que liberam cosméticos exclusivos (ver MISSION_ITEMS) ---
    (31, 'Jogue 30 partidas', 30, 25, 'Média', 'games'),
    (32, 'Vença 5 vezes um bot com rating 1500+', 5, 40, 'Difícil', 'wins_1500'),
    (33, 'Dê xeque-mate em 10 partidas', 10, 60, 'Difícil', 'checkmate_wins'),
    (34, 'Vença 5 vezes um bot com rating 2000+', 5, 90, 'Difícil', 'wins_2000'),
    (35, 'Vença de pretas 3 vezes um bot com rating 2000+', 3, 150, 'Difícil', 'black_wins_2000'),
    (36, 'Vença 10 partidas', 10, 30, 'Média', 'wins'),
    (37, 'Vença 15 partidas com as pretas', 15, 45, 'Difícil', 'wins_black'),
    (38, 'Vença 3 partidas sem capturar peças', 3, 70, 'Difícil', 'no_capture_wins'),
    (39, 'Vença 10 vezes um bot com rating 2000+', 10, 120, 'Difícil', 'wins_2000'),
    (40, 'Vença de pretas 8 vezes um bot com rating 2000+', 8, 200, 'Difícil', 'black_wins_2000'),
    # --- missões de Estudos (problemas resolvidos, sincronizados por conta) ---
    (41, 'Estudos: resolva 1 problema', 1, 10, 'Fácil', 'study_solved'),
    (42, 'Estudos: resolva 10 problemas', 10, 15, 'Fácil', 'study_solved'),
    (43, 'Estudos: resolva 25 problemas', 25, 20, 'Fácil', 'study_solved'),
    (44, 'Estudos: resolva 50 problemas', 50, 30, 'Média', 'study_solved'),
    (45, 'Estudos: resolva 100 problemas', 100, 45, 'Média', 'study_solved'),
    (46, 'Estudos: resolva 250 problemas', 250, 70, 'Média', 'study_solved'),
    (47, 'Estudos: resolva 500 problemas', 500, 110, 'Difícil', 'study_solved'),
    (48, 'Estudos: resolva 1.000 problemas', 1000, 180, 'Difícil', 'study_solved'),
    (49, 'Estudos: resolva os 2.500 problemas', 2500, 400, 'Difícil', 'study_solved'),
    (50, 'Estudos: resolva 25 problemas de mate', 25, 35, 'Média', 'study_mate'),
    (51, 'Estudos: resolva 100 problemas de mate', 100, 80, 'Difícil', 'study_mate'),
    (52, 'Estudos: resolva 25 de Ataque', 25, 30, 'Média', 'study_attack'),
    (53, 'Estudos: resolva 25 de Defesa', 25, 30, 'Média', 'study_defense'),
    (54, 'Estudos: resolva 25 de Avanços de peão', 25, 30, 'Média', 'study_pawn'),
    (55, 'Estudos: resolva 25 de Cavalos', 25, 30, 'Média', 'study_knight'),
    (56, 'Estudos: resolva 25 de Bispos', 25, 30, 'Média', 'study_bishop'),
    (57, 'Estudos: resolva 25 de Dama', 25, 30, 'Média', 'study_queen'),
    (58, 'Estudos: resolva 25 de Rei', 25, 30, 'Média', 'study_king'),
    (59, 'Estudos: resolva 10 em cada tema', 10, 60, 'Média', 'study_each_theme'),
    (60, 'Estudos: resolva 100 em cada tema', 100, 220, 'Difícil', 'study_each_theme'),
    # --- missões de gambitos (exercícios resolvidos, sincronizados por conta) ---
    (61, 'Gambitos: resolva 1 exercício', 1, 10, 'Fácil', 'gambit_solved'),
    (62, 'Gambitos: resolva 10 exercícios', 10, 15, 'Fácil', 'gambit_solved'),
    (63, 'Gambitos: resolva 25 exercícios', 25, 20, 'Fácil', 'gambit_solved'),
    (64, 'Gambitos: resolva 50 exercícios', 50, 35, 'Média', 'gambit_solved'),
    (65, 'Gambitos: resolva 100 exercícios', 100, 55, 'Média', 'gambit_solved'),
    (66, 'Gambitos: resolva 250 exercícios', 250, 110, 'Difícil', 'gambit_solved'),
    (67, 'Gambitos: resolva os 500 exercícios', 500, 250, 'Difícil', 'gambit_solved'),
    (68, 'Gambitos: resolva 10 em cada gambito', 10, 70, 'Média', 'gambit_each'),
    (69, 'Gambitos: resolva 25 em cada gambito', 25, 140, 'Difícil', 'gambit_each'),
    (70, 'Gambitos: complete os 10 gambitos', 50, 300, 'Difícil', 'gambit_each'),
    (71, 'Gambitos: complete o Gambito do Rei', 50, 60, 'Média', 'gambit_kings'),
    (72, 'Gambitos: complete o Gambito da Dama', 50, 60, 'Média', 'gambit_queens'),
    (73, 'Gambitos: complete o Gambito Evans', 50, 60, 'Média', 'gambit_evans'),
    (74, 'Gambitos: complete o Gambito Dinamarquês', 50, 60, 'Média', 'gambit_danish'),
    (75, 'Gambitos: complete o Gambito Escocês', 50, 60, 'Média', 'gambit_scotch'),
    (76, 'Gambitos: complete o Gambito Budapeste', 50, 60, 'Média', 'gambit_budapest'),
    (77, 'Gambitos: complete o Gambito Benko', 50, 60, 'Média', 'gambit_benko'),
    (78, 'Gambitos: complete o Gambito Letão', 50, 60, 'Média', 'gambit_latvian'),
    (79, 'Gambitos: complete o Gambito Englund', 50, 60, 'Média', 'gambit_englund'),
    (80, 'Gambitos: complete o Gambito Smith-Morra', 50, 60, 'Média', 'gambit_smith-morra'),
    # MISSOES_EXTRA_FIM
]

# Selo de um bot oficial: exige vencer esse bot esta quantidade de vezes (partidas reais, não restauradas).
SEAL_WINS_REQUIRED = 3
