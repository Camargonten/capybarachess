"""Ciclo 7 (arte): inventario/formato/peso dos SVG em si.

Delta ciclo 8 (arte, auditavel): +conjunto Festa Junina
(capa/moldura/skin = catalogo 89->92, capas 32->33, molduras
24->25, skins 27->28, total SVG 475->489, precache capas
19->20 com junina; as 13 antigas fora seguem decisao pendente),
capas capyking/divine/memes refeitas (teto capas 9887->7797,
maior agora galaxy; divine desceu p/ 4438), skin meme refeita,
15 avatares refeitos sem <text> (whitelist so loja) e cache
beta344 em capas/skins/moldura junina.

Delta ciclo 9 (arte, auditavel): +conjunto Sakura (capa/moldura/
skin = catalogo 92->95, capas 33->34, molduras 25->26, skins
28->29, total SVG 489->503, precache capas 20->21 com sakura;
as 13 antigas fora seguem decisao pendente), 5 capas refeitas
(penta_prism/storm/solar, knights, check), 5 molduras refeitas
(marble/steel/bronze/cafe/rio), adesivo rei, mineral capivara e
motivo nas skins BR; cache beta344 so nos tocados (junina c8,
demais molduras/vazios c6, adesivos c5 menos rei c9, minerais
todos c9 pela URL templada unica).

Delta ciclo 10 (arte, auditavel): redesenho sem item novo --
motivo nas 10 skins penta, 6 capas com cena (galaxy desceu de
7797 p/ 2930; teto da classe cai p/ 6188, banner_carnaval) e 6
molduras penta fora do rosto; cache beta344 so em
CSS/capas/skins/molduras penta refeitas (i18n/studies/rei/
minerais c9, junina c8, demais molduras/vazios c6). Catalogo
95, precache 150 e inventario 503 nao mudam.

Delta ciclo 11 (arte, auditavel): as 4 molduras penta restantes
(nebula/ocean/frost/solar) e as 4 capas P1 (penta_nebula/frost/
solar, estacoes) refeitas, gerador velho aposentado; cache
beta344 so em CSS/capas/4 molduras (skins c10, junina c8,
sakura/refeitas c9, demais molduras/vazios c6).

Delta ciclo 12 (arte, auditavel): as 9 molduras classicas +
marble refeitas (motivo fora do rosto; teto frames cai p/ 2267,
frame_junina), capas carnaval/aurora aparadas (teto banners cai
p/ 5992, banner_sakura) e grandmaster/prism/mate/knights
refeitas; cache beta344 so em CSS/capas/10 molduras (lista
c6 de molduras do SW esvaziou, marble sai da c9; skins c10,
penta c11, vazios c6).

Especificacao: reports/ciclo7-qa.md secao 2. So leitura de
arquivos: sem Flask, sem banco, sem rede, sem node. Nao trava
desenho nem hash de arquivo (retoque legitimo nao pode virar
re-pin cego); trava fechamento nos dois sentidos (orfaa e
faltante reprovam), viewBox exato, teto de peso exato medido na
entrega do ciclo 7, zero emoji, <text> so na whitelist nomeada
e a classificacao de assinatura como ela esta hoje.

Assinatura: o gate (scripts/check_asset_signatures.py) assina
avatares+capas+icone (59) e proibe assinatura nas pecas/skins
cburnett (336). Frames/minerals ja carregam o marcador fora do
gate; stickers/empty/pentacoin nao carregam. Expandir o gate
p/ essas classes e DECISAO PENDENTE (mexe em arquivo servido,
cache e gate) -- este teste trava a classificacao atual exata
e nao assina nada por conta propria. Skin pixel segue na
classe cburnett ate decisao do Gabriel.
"""
import pathlib
import re
import unittest
import xml.etree.ElementTree as ET

ROOT = pathlib.Path(__file__).resolve().parent.parent
STATIC = ROOT / "static"
HTML = (ROOT / "templates" / "index.html" / "index.html").read_text(
    encoding="utf-8")
SW = (STATIC / "sw.js").read_text(encoding="utf-8")
CSS = (STATIC / "capybara-beta.css").read_text(encoding="utf-8")
PENTACOIN_PY = (ROOT / "core" / "pentacoin.py").read_text(encoding="utf-8")

MARKER = "<dc:creator>Capybara Chess</dc:creator>"
PIECES = {"wK", "wQ", "wR", "wB", "wN", "wP",
          "bK", "bQ", "bR", "bB", "bN", "bP"}
# Utilitarios do catalogo sem arte propria (whitelist nomeada,
# ciclo7-qa 2.2.1): completam os 89 do shopCatalog.
UTILITY_IDS = {"name_effect_penta", "aura_penta", "showcase_slot_penta",
               "stickers_penta", "name_color_mata",
               "name_color_atlantico", "name_color_ipe"}  # rodada 350
# <text> legitimo: nome/letra do personagem (7 avatares apos o
# ciclo 7 tirar camargo/gm_legend/erick/pedro) + material de loja.
# Ciclo 8: os 7 avatares com <text> foram refeitos sem texto;
# sobra so o material de loja.
TEXT_WHITELIST = {"store/feature-graphic.svg"}
# Literais removidos pela arte do ciclo 7: nao voltam.
TEXT_REMOVED = {"avatars/camargo.svg": "SUPER GM",
                "avatars/gm_legend.svg": ">GM<",
                "avatars/erick.svg": ">IM<",
                "avatars/pedro.svg": ">NM<",
                # Ciclo 8: texto ilegivel removido dos humanos/fish
                "avatars/anonimus.svg": ">GM<",
                "avatars/dill.svg": ">FM<",
                "avatars/fish.svg": "STOCKFISH",
                "avatars/capivara_do_grau.svg": ">1750<",
                "avatars/grilo_do_tabuleiro.svg": ">GM<",
                "avatars/mito_da_lagoa.svg": "MITO",
                "avatars/rei_da_lagoa.svg": ">1967<"}
FLAGS = {"ar", "br", "cn", "cu", "de", "eg", "es", "fr", "gb", "ge",
         "hu", "in", "it", "jp", "kr", "lv", "mx", "ng", "nl", "no",
         "pl", "pt", "ru", "se", "tr", "us", "uz"}
# classe -> (contagem exata, viewBox exato, teto exato medido do
# maior arquivo na entrega do ciclo 7, marcadores de assinatura)
CLASSES = {
    "banners": (49, "0 0 600 200", 5992, 49),    # maior: banner_sakura (ciclo 12: carnaval/aurora aparadas)
    "frames": (41, "0 0 100 100", 2267, 41),     # maior: frame_junina (ciclo 12: pantanal refeita desceu)
    "avatars": (26, "0 0 100 100", 3049, 26),    # maior: camargo (busto)
    "stickers": (8, "0 0 96 96", 1614, 0),       # maior: camargo
    "empty": (5, "0 0 96 96", 2851, 0),          # maior: empty_amigos
    "minerals": (11, "0 0 34 34", 1015, 11),     # maior: mineral_capivara
    "pieces": (12, "0 0 45 45", 1287, 0),        # maior: bN (cburnett)
    "flags": (27, "0 0 30 20", 2262, 0),         # maior: us
    "store": (1, "0 0 1024 500", 4521, 1),       # feature-graphic
}
SKIN_COUNT = 44
SKIN_PIECE_TETO = 4138       # maior peca: galaxy/bN
SKIN_TOTAL_TETO = 32862      # skin mais pesada: galaxy (soma das 12)
SKIN_PIXEL_TETO = 15966      # trava o "pixel leve" do ciclo 6
# raiz de static/: arquivo -> (viewBox, teto exato medido, marcador)
ROOT_SVG = {
    "camargo-bust.svg": ("0 0 100 100", 2737, 1),
    "camargo-guide.svg": ("0 0 120 140", 3567, 1),
    "capybara-icon.svg": ("0 0 512 512", 4313, 1),
    "capybara-icon-small.svg": ("0 0 512 512", 2421, 1),
    "pentacoin.svg": ("0 0 64 64", 989, 0),
}
# Precache opcional do SW como esta na entrega (conjunto exato
# por classe, com o ?v= que o template usa naquela classe).
# Capas: 19 das 32 (ciclo 5/6/7); precachear as 13 restantes e
# peso de install = decisao pendente, nao entra calado aqui.
PRECACHE_BANNERS = {
    "banner_rook", "banner_king", "banner_grandmaster",
    "banner_caramelo", "banner_oceano", "banner_estacoes",
    "banner_mate", "banner_pawn", "banner_lava", "banner_penta_aurora",
    "banner_penta_ember", "banner_penta_bloom", "banner_penta_nebula",
    "banner_penta_frost", "banner_penta_ocean", "banner_penta_prism",
    "banner_penta_solar", "banner_penta_storm", "banner_penta_void",
    "banner_junina", "banner_sakura",
    "banner_jardim", "banner_biblioteca", "banner_farol", "banner_varzea", "banner_cerrado", "banner_serra", "banner_sertao", "banner_capoeira", "banner_maria_fumaca", "banner_lencois", "banner_frevo", "banner_boi_bumba", "banner_egito", "banner_estrelada", "banner_amazonia"}  # rodada 350: capas novas entram; 13 antigas nao
PRECACHE_AVATARS_C7 = {"capivara_king", "emperor", "governor", "pirate",
                       "sailor", "capivara_carinhosa", "camargo", "bot_generic",
                       "gm_legend", "erick", "pedro",
                       # Beta 345: medalhas de titulo offline
                       "dill", "anonimus", "fish", "rei_da_lagoa"}


def segment(text, start_marker, end_marker):
    start = text.index(start_marker)
    return text[start:text.index(end_marker, start)]


def stems(folder):
    return {p.stem for p in (STATIC / folder).glob("*.svg")}


def catalog_ids():
    seg = segment(HTML, "const shopCatalog = [", "\n        ];")
    return re.findall(r"\['([a-z0-9_]+)',", seg)


class Ciclo7ArteTest(unittest.TestCase):
    def test_1_inventario_fechado_dois_sentidos(self):
        catalog = catalog_ids()
        self.assertEqual(len(catalog), 141)  # rodada 350: +48 -2
        self.assertEqual(len(set(catalog)), 141)
        banners = {i for i in catalog if i.startswith("banner_")}
        frames = {i for i in catalog if i.startswith("frame_")}
        skins = {i[len("skin_"):] for i in catalog
                 if i.startswith("skin_")}
        rest = set(catalog) - banners - frames - {
            "skin_" + s for s in skins}
        self.assertEqual(rest, UTILITY_IDS)
        # capas: catalogo = mapa bannerArtFiles = arquivos
        art_map = segment(HTML, "const bannerArtFiles = {", "\n        };")
        map_ids = set(re.findall(r"^\s+(banner_[a-z0-9_]+):", art_map,
                                 re.M))
        self.assertEqual(banners, map_ids)
        self.assertEqual(banners, stems("banners"))
        for item_id in map_ids:
            self.assertIn(f"{item_id}: 'banners/{item_id}.svg'", art_map)
        # molduras: catalogo = FRAME_IDS = arquivos = CSS
        frame_seg = segment(HTML, "const FRAME_IDS = new Set([", "]);")
        frame_ids = set(re.findall(r"'(frame_[a-z0-9_]+)'", frame_seg))
        self.assertEqual(frames, frame_ids)
        self.assertEqual(frames, stems("frames"))
        css_frames = set(re.findall(r"frames/(frame_[a-z0-9_]+)\.svg"
                                    r"\?v=beta351", CSS))
        # ciclo 8: junina em beta344; ciclo 9: sakura + 4 refeitas
        # em beta344 (marble subiu p/ c12 no ciclo 12).
        frames_c9 = {"frame_sakura", "frame_steel",
                     "frame_bronze", "frame_cafe", "frame_rio"}
        # ciclo 10: 6 molduras penta refeitas em beta344
        frames_c10 = {"frame_penta_prism", "frame_penta_void",
                      "frame_penta_storm", "frame_penta_bloom",
                      "frame_penta_ember", "frame_penta_aurora"}
        # ciclo 11: 4 molduras penta restantes em beta344
        frames_c11 = {"frame_penta_nebula", "frame_penta_ocean",
                      "frame_penta_frost", "frame_penta_solar"}
        # ciclo 12: 9 classicas + marble em beta344 (c6 esvaziou)
        frames_c12 = {"frame_oak", "frame_royal", "frame_ruby",
                      "frame_emerald", "frame_sapphire",
                      "frame_obsidian", "frame_crown",
                      "frame_pantanal", "frame_carnaval",
                      "frame_marble"}
        self.assertEqual(
            frames - {"frame_junina"} - frames_c9 - frames_c10
            - frames_c11
            - {"frame_jardim", "frame_biblioteca", "frame_farol", "frame_varzea", "frame_cerrado", "frame_serra", "frame_sertao", "frame_capoeira", "frame_maria_fumaca", "frame_lencois", "frame_frevo", "frame_boi_bumba", "frame_egito", "frame_estrelada", "frame_amazonia"}, frames_c12)  # rodada 350
        self.assertEqual(css_frames, frames)  # mescla: uniforme beta344
        self.assertIn("frames/frame_junina.svg?v=beta351", CSS)
        for name in frames_c9:
            self.assertIn(f"frames/{name}.svg?v=beta351", CSS, name)
        for name in frames_c10:
            self.assertIn(f"frames/{name}.svg?v=beta351", CSS, name)
        for name in frames_c11:
            self.assertIn(f"frames/{name}.svg?v=beta351", CSS, name)
        for name in frames_c12:
            self.assertIn(f"frames/{name}.svg?v=beta351", CSS, name)
        # skins: catalogo = PIECE_SKIN_FOLDERS = pastas, 12 pecas cada
        skin_seg = segment(HTML, "const PIECE_SKIN_FOLDERS = new Set([",
                           "]);")
        folders = set(re.findall(r"'([a-z0-9_]+)'", skin_seg))
        self.assertEqual(skins, folders)
        on_disk = {p.name for p in (STATIC / "skins").iterdir()
                   if p.is_dir()}
        self.assertEqual(skins, on_disk)
        self.assertEqual(len(skins), SKIN_COUNT)
        for skin in skins:
            self.assertEqual(
                {p.stem for p in (STATIC / "skins" / skin).glob("*.svg")},
                PIECES, skin)
        self.assertEqual(stems("pieces"), PIECES)
        # adesivos: template = STICKER_IDS do back = arquivos
        tpl_stickers = set(re.findall(
            r"/static/stickers/([a-z0-9_]+)\.svg\?v=beta351", HTML))
        # ciclo 9: adesivo rei refeito sobe p/ beta344 sozinho
        tpl_stickers |= set(re.findall(
            r"/static/stickers/([a-z0-9_]+)\.svg\?v=beta351", HTML))
        back_seg = segment(PENTACOIN_PY, "STICKER_IDS = frozenset({", "})")
        back_stickers = set(re.findall(r"'([a-z0-9_]+)'", back_seg))
        self.assertEqual(tpl_stickers, back_stickers)
        self.assertEqual(tpl_stickers, stems("stickers"))
        # vazios e minerais: ids citados no template = arquivos
        tpl_empty = {"empty_" + i for i in re.findall(
            r"/static/empty/empty_([a-z0-9_]+)\.svg\?v=beta351", HTML)}
        self.assertEqual(tpl_empty, stems("empty"))
        mineral_seg = segment(HTML, "const known = ['livro'", "];")
        mineral_ids = {"mineral_" + i for i in
                       re.findall(r"'([a-z0-9_]+)'", mineral_seg)}
        self.assertEqual(mineral_ids, stems("minerals"))
        # avatares: ids que o front monta = arquivos (26)
        bonus_seg = segment(HTML, "const BONUS_BOT_AVATARS = {", "};")
        front_avatars = set(re.findall(r"\d+: '([a-z0-9_]+)'", bonus_seg))
        front_avatars |= set(re.findall(r"/static/avatars/([a-z0-9_]+)"
                                        r"\.svg", HTML))
        self.assertEqual(front_avatars, stems("avatars"))
        self.assertEqual(stems("flags"), FLAGS)
        # nenhuma pasta/arquivo SVG fora das classes conhecidas
        dirs = {p.name for p in STATIC.iterdir()
                if p.is_dir() and any(p.rglob("*.svg"))}
        self.assertEqual(dirs, set(CLASSES) | {"skins"})
        self.assertEqual({p.name for p in STATIC.glob("*.svg")},
                         set(ROOT_SVG))
        total = len(list(STATIC.rglob("*.svg")))
        self.assertEqual(total, 713)  # rodada 350: +210 SVG

    def test_2_formato_e_peso_por_classe(self):
        for folder, (count, viewbox, teto, _sig) in CLASSES.items():
            files = sorted((STATIC / folder).glob("*.svg"))
            self.assertEqual(len(files), count, folder)
            for path in files:
                root = ET.parse(path).getroot()
                self.assertTrue(root.tag.endswith("svg"), path.name)
                self.assertEqual(root.get("viewBox"), viewbox, path.name)
                self.assertLessEqual(path.stat().st_size, teto, path.name)
        skin_files = sorted((STATIC / "skins").rglob("*.svg"))
        self.assertEqual(len(skin_files), SKIN_COUNT * 12)
        for path in skin_files:
            root = ET.parse(path).getroot()
            self.assertEqual(root.get("viewBox"), "0 0 45 45",
                             str(path))
            self.assertLessEqual(path.stat().st_size, SKIN_PIECE_TETO,
                                 str(path))
        for skin_dir in sorted((STATIC / "skins").iterdir()):
            total = sum(p.stat().st_size
                        for p in skin_dir.glob("*.svg"))
            self.assertLessEqual(total, SKIN_TOTAL_TETO, skin_dir.name)
            if skin_dir.name == "pixel":
                self.assertLessEqual(total, SKIN_PIXEL_TETO)
        for name, (viewbox, teto, _sig) in ROOT_SVG.items():
            path = STATIC / name
            self.assertEqual(ET.parse(path).getroot().get("viewBox"),
                             viewbox, name)
            self.assertLessEqual(path.stat().st_size, teto, name)
        # arte e desenho, nao codigo: zero referencia externa/script
        for path in STATIC.rglob("*.svg"):
            text = path.read_text(encoding="utf-8")
            self.assertIsNone(re.search(
                r'href\s*=\s*"https?:|<image|<script|\son\w+\s*=',
                text, re.I), str(path))

    def test_3_sem_emoji_e_texto_so_na_whitelist(self):
        with_text = set()
        for path in STATIC.rglob("*.svg"):
            text = path.read_text(encoding="utf-8")
            emoji = [c for c in text
                     if 0x1F000 <= ord(c) <= 0x1FAFF
                     or 0x2600 <= ord(c) <= 0x27BF or ord(c) == 0xFE0F]
            self.assertEqual(emoji, [], str(path))
            if "<text" in text:
                with_text.add(str(path.relative_to(STATIC)))
        self.assertEqual(with_text, TEXT_WHITELIST)
        for rel, literal in TEXT_REMOVED.items():
            text = (STATIC / rel).read_text(encoding="utf-8")
            self.assertNotIn("<text", text, rel)
            self.assertNotIn(literal, text, rel)

    def test_4_classificacao_de_assinatura_exata(self):
        # Tabela atual; expandir o gate e decisao pendente (ver
        # docstring). Pixel/cburnett sem assinatura de autoria.
        for folder, (_n, _vb, _teto, signed) in CLASSES.items():
            got = sum(MARKER in p.read_text(encoding="utf-8")
                      for p in (STATIC / folder).glob("*.svg"))
            self.assertEqual(got, signed, folder)
        skin_signed = sum(MARKER in p.read_text(encoding="utf-8")
                          for p in (STATIC / "skins").rglob("*.svg"))
        self.assertEqual(skin_signed, 0)
        for name, (_vb, _teto, signed) in ROOT_SVG.items():
            got = MARKER in (STATIC / name).read_text(encoding="utf-8")
            self.assertEqual(got, bool(signed), name)

    def test_5_precache_par_exato_por_classe(self):
        shell = segment(SW, "const APP_SHELL = [", "\n];")
        self.assertEqual(set(re.findall(r"'(banner_[a-z0-9_]+)'", shell)),
                         PRECACHE_BANNERS)
        self.assertIn(".map(id => `/static/banners/${id}.svg"
                      "?v=beta351`)", shell)  # ciclo 15: capas refeitas
        avatar_seg = segment(shell, "...['capivara_king'", ".map(id =>")
        self.assertEqual(set(re.findall(r"'([a-z0-9_]+)'", avatar_seg)),
                         PRECACHE_AVATARS_C7)
        self.assertIn("`/static/avatars/${id}.svg?v=beta351`", shell)
        self.assertIn("'/static/camargo-bust.svg?v=beta351'", shell)
        frames_c9 = {"frame_sakura", "frame_steel",
                     "frame_bronze", "frame_cafe", "frame_rio"}
        frames_c10 = {"frame_penta_prism", "frame_penta_void",
                      "frame_penta_storm", "frame_penta_bloom",
                      "frame_penta_ember", "frame_penta_aurora"}
        frames_c11 = {"frame_penta_nebula", "frame_penta_ocean",
                      "frame_penta_frost", "frame_penta_solar"}
        # ciclo 12: lista c6 de molduras esvaziou; as 10 classicas
        # + marble em lista c12 propria
        frame_seg = segment(shell, "...['frame_oak'", ".map(id =>")
        self.assertEqual(
            set(re.findall(r"'(frame_[a-z0-9_]+)'", frame_seg)),
            stems("frames") - {"frame_junina"} - frames_c9
            - frames_c10 - frames_c11
            - {"frame_jardim", "frame_biblioteca", "frame_farol", "frame_varzea", "frame_cerrado", "frame_serra", "frame_sertao", "frame_capoeira", "frame_maria_fumaca", "frame_lencois", "frame_frevo", "frame_boi_bumba", "frame_egito", "frame_estrelada", "frame_amazonia"})  # rodada 350: lista propria
        self.assertIn("`/static/frames/${id}.svg?v=beta351`", shell)
        self.assertNotIn("`/static/frames/${id}.svg?v=beta339c6`",
                         shell)
        self.assertIn("'/static/frames/frame_junina.svg?v=beta351'",
                      shell)
        frame_c9_seg = segment(shell, "...['frame_bronze'",
                               ".map(id =>")
        self.assertEqual(set(re.findall(r"'(frame_[a-z0-9_]+)'",
                                        frame_c9_seg)), frames_c9)
        self.assertIn("`/static/frames/${id}.svg?v=beta351`", shell)
        frame_c10_seg = segment(shell, "...['frame_penta_aurora'",
                                ".map(id =>")
        self.assertEqual(set(re.findall(r"'(frame_[a-z0-9_]+)'",
                                        frame_c10_seg)), frames_c10)
        self.assertIn("`/static/frames/${id}.svg?v=beta351`",
                      shell)
        frame_c11_seg = segment(shell, "...['frame_penta_nebula'",
                                ".map(id =>")
        self.assertEqual(set(re.findall(r"'(frame_[a-z0-9_]+)'",
                                        frame_c11_seg)), frames_c11)
        self.assertIn("`/static/frames/${id}.svg?v=beta351`",
                      shell)
        sticker_seg = segment(shell, "...['capivara','camargo'",
                              ".map(id =>")
        self.assertEqual(set(re.findall(r"'([a-z0-9_]+)'", sticker_seg)),
                         stems("stickers") - {"rei"})
        self.assertIn("`/static/stickers/${id}.svg?v=beta351`", shell)
        # ciclo 9: rei refeito em lista propria beta344
        self.assertIn("...['rei'].map(id => "
                      "`/static/stickers/${id}.svg?v=beta351`)", shell)
        mineral_seg = segment(shell, "...['super_brilhante'", ".map(id =>")
        self.assertEqual({"mineral_" + i for i in
                          re.findall(r"'([a-z0-9_]+)'", mineral_seg)},
                         stems("minerals"))
        self.assertIn("`/static/minerals/mineral_${id}.svg?v=beta351`",
                      shell)  # ciclo 9: mineral capivara, URL unica
        empty_seg = segment(shell, "...['procurando'", ".map(id =>")
        self.assertEqual({"empty_" + i for i in
                          re.findall(r"'([a-z0-9_]+)'", empty_seg)},
                         stems("empty"))
        self.assertIn("`/static/empty/empty_${id}.svg?v=beta351`", shell)
        skin_seg = segment(shell, "...['emerald'", ".flatMap")
        skin_ids = set(re.findall(r"'([a-z0-9_]+)'", skin_seg))
        self.assertEqual(skin_ids,
                         {p.name for p in (STATIC / "skins").iterdir()})
        self.assertIn("`/static/skins/${skin}/wN.svg?v=beta351`", shell)
        self.assertIn("`/static/skins/${skin}/bQ.svg?v=beta351`", shell)


if __name__ == "__main__":
    unittest.main()
