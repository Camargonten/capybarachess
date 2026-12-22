"""Ciclo 9 (arte): conjunto Sakura + resto fraco refeito.

So leitura de arquivos e constantes (sem Flask/banco/rede):
preco duplo exato back=front (90 camarcoins = 1 pentacoin;
810/900/990 = 9/10/11P e preco PROPOSTO, decisao do Gabriel a
confirmar), nomes nos 10 idiomas (uniao 1600 -> 1603), cache
beta344 coerente so nos assets tocados (junina segue c8,
beta.js c7, vazios c6), precache do conjunto novo sem precachear
as 13 capas antigas (decisao pendente) e sem estourar o teto de
runtime (220), pesos medidos dos refeitos sem <text>/emoji e
motivo de tema no pattern das 4 skins BR (48 pecas) com
contraste das brancas cafe/rio na casa clara. Inventario fechado
geral segue em test_ciclo7_arte (delta c9).
"""
import json
import pathlib
import re
import sys
import unittest

ROOT = pathlib.Path(__file__).resolve().parent.parent
STATIC = ROOT / "static"
HTML = (ROOT / "templates" / "index.html" / "index.html").read_text(
    encoding="utf-8")
SW = (STATIC / "sw.js").read_text(encoding="utf-8")
CSS = (STATIC / "capybara-beta.css").read_text(encoding="utf-8")
sys.path.insert(0, str(ROOT))
from core.constants import SHOP_ITEMS  # noqa: E402
from core.pentacoin import DUAL_PRICE_ITEM_NAMES, PENTACOIN_ITEMS  # noqa: E402

SAKURA = {"frame_sakura": (810, 9, "Moldura Sakura"),
          "banner_sakura": (900, 10, "Capa Sakura"),
          "skin_sakura": (990, 11, "Peças Sakura")}
LANGS = ["en", "es", "fr", "de", "ru", "hi", "zh", "uk", "tr", "ar"]
# secoes i18n apos +3 nomes sakura (additional) sobre o ciclo 8
I18N_SECTIONS = {
    "en": (321, 223, 1165), "es": (321, 223, 1165),
    "fr": (321, 223, 1165), "de": (22, 534, 1165),
    "ru": (22, 534, 1165), "hi": (22, 534, 1165),
    "zh": (23, 1649, 37), "uk": (23, 1649, 37),
    "tr": (23, 1649, 37), "ar": (23, 1649, 37)}
CAPAS_REFEITAS = ["banner_sakura", "banner_penta_prism",
                  "banner_penta_storm", "banner_penta_solar",
                  "banner_knights", "banner_check"]
MOLDURAS_REFEITAS = ["frame_sakura", "frame_marble", "frame_steel",
                     "frame_bronze", "frame_cafe", "frame_rio"]
# as 13 capas fora do precache (decisao pendente, ciclo 7 final)
FORA_PRECACHE = {"banner_knight", "banner_bishop",
                 "banner_queen", "banner_check", "banner_knights",
                 "banner_capyking", "banner_memes", "banner_galaxy",
                 "banner_divine", "banner_rio", "banner_pantanal",
                 "banner_cafe", "banner_carnaval"}
# marcador do motivo no pattern de cada skin BR (brancas/pretas)
MOTIVO_BR = {"rio": ("#0e7490", "#99f6e4"),
             "pantanal": ("#3f6212", "#fcd34d"),
             "cafe": ("#7c4a21", "#e7c9a9"),
             "carnaval": ("#22c55e", "#facc15")}


class Ciclo9ArteTest(unittest.TestCase):
    def test_1_sakura_preco_duplo_back_front_exato(self):
        for item, (camar, penta, nome) in SAKURA.items():
            self.assertEqual(SHOP_ITEMS[item], camar, item)
            self.assertEqual(PENTACOIN_ITEMS[item], penta, item)
            self.assertEqual(camar, penta * 90, item)
            self.assertEqual(DUAL_PRICE_ITEM_NAMES[item], nome, item)
            self.assertIn(f"['{item}', '{nome}', {camar}]", HTML)
            self.assertIn(f"['{item}',{penta}]", HTML)
            self.assertIn(
                f"'{item}'",
                HTML.split("const DUAL_PRICE_ITEMS = new Set([")[1]
                .split("]);")[0])
        self.assertIn("banner_sakura: 'banners/banner_sakura.svg'", HTML)
        self.assertIn("'frame_sakura'", HTML.split("FRAME_IDS")[1]
                      .split("]);")[0])
        self.assertIn("'sakura'", HTML.split("PIECE_SKIN_FOLDERS")[1]
                      .split("]);")[0])
        self.assertIn(".frame-frame_sakura::after", CSS)
        # catalogo fecha nos dois lados com o delta exato do ciclo
        self.assertEqual(len(SHOP_ITEMS), 97)  # rodada 350: +48
        self.assertEqual(len(PENTACOIN_ITEMS), 52)  # rodada 350: -2 musica
        self.assertEqual(len(DUAL_PRICE_ITEM_NAMES), 18)
        catalogo = HTML.split("const shopCatalog = [")[1].split("\n        ];")[0]
        self.assertEqual(len(re.findall(r"\['[a-z0-9_]+',", catalogo)), 141)

    def test_2_sakura_nomes_10_idiomas_uniao_1603(self):
        for lang in LANGS:
            text = (STATIC / "i18n" / f"{lang}.js").read_text(
                encoding="utf-8")
            data = json.loads(re.search(r"=(\{.*\});?\s*$", text,
                                         re.S).group(1))
            page, additional, feature = I18N_SECTIONS[lang]
            self.assertEqual(len(data["page"]), page, lang)
            self.assertEqual(len(data["additional"]), additional, lang)
            self.assertEqual(len(data["feature"]), feature, lang)
            union = set()
            for section in data.values():
                union |= set(section)
            self.assertEqual(len(union), 1676, lang)  # Beta 345: +6 frases do redesign
            for _item, (_c, _p, nome) in SAKURA.items():
                self.assertIn(nome, data["additional"], (lang, nome))
                self.assertTrue(data["additional"][nome].strip(),
                                (lang, nome))

    def test_3_refeitos_leves_sem_texto_nem_emoji(self):
        for name in CAPAS_REFEITAS:
            path = STATIC / "banners" / f"{name}.svg"
            self.assertLessEqual(path.stat().st_size, 6000, name)
            self.assertNotIn("<text", path.read_text(encoding="utf-8"),
                             name)
        for name in MOLDURAS_REFEITAS:
            path = STATIC / "frames" / f"{name}.svg"
            self.assertLessEqual(path.stat().st_size, 2457, name)
            self.assertNotIn("<text", path.read_text(encoding="utf-8"),
                             name)
        # moldura rio refeita sem a carinha no topo do ciclo 6
        rio = (STATIC / "frames" / "frame_rio.svg").read_text(
            encoding="utf-8")
        self.assertNotIn('cy="14"', rio)
        # skin sakura leve, faixa vermelhao na base das 12 pecas
        skin = sorted((STATIC / "skins" / "sakura").glob("*.svg"))
        self.assertEqual(len(skin), 12)
        self.assertLessEqual(sum(p.stat().st_size for p in skin), 26000)
        for path in skin:
            self.assertLessEqual(path.stat().st_size, 3200, path.name)
            self.assertIn("#c73e2e", path.read_text(encoding="utf-8"),
                          path.name)
        # adesivo rei e mineral capivara dentro do teto da classe
        self.assertLessEqual(
            (STATIC / "stickers" / "rei.svg").stat().st_size, 1614)
        self.assertLessEqual(
            (STATIC / "minerals" / "mineral_capivara.svg")
            .stat().st_size, 1015)
        for rel in ("stickers/rei.svg", "minerals/mineral_capivara.svg"):
            text = (STATIC / rel).read_text(encoding="utf-8")
            self.assertNotIn("<text", text, rel)
            self.assertEqual(
                [c for c in text if ord(c) >= 0x1F000], [], rel)

    def test_4_motivo_skins_br_e_contraste_cafe_rio(self):
        for skin, (marca_w, marca_b) in MOTIVO_BR.items():
            for path in sorted((STATIC / "skins" / skin).glob("*.svg")):
                text = path.read_text(encoding="utf-8")
                pattern = re.search(r'<pattern id="p".*?</pattern>',
                                    text, re.S).group(0)
                # crosshatch generico do ciclo 2 nao volta
                self.assertNotIn('stroke="#ffffff"', pattern, str(path))
                marca = marca_w if path.name.startswith("w") else marca_b
                self.assertIn(marca, pattern, str(path))
        # brancas cafe/rio: fim do gradiente escurecido (casa clara)
        cafe_w = (STATIC / "skins" / "cafe" / "wK.svg").read_text(
            encoding="utf-8")
        self.assertIn("#b57e3e", cafe_w)
        self.assertNotIn("#d9b382", cafe_w)
        rio_w = (STATIC / "skins" / "rio" / "wK.svg").read_text(
            encoding="utf-8")
        self.assertIn("#0da678", rio_w)
        self.assertNotIn("#34d399", rio_w)

    def test_5_cache_c9_coerente_e_precache_sem_estourar(self):
        # ciclo 10: CSS/capas/skins sobem p/ beta344; i18n,
        # molduras do ciclo 9, rei e minerais seguem beta344
        self.assertIn("capybara-beta.css?v=beta350", HTML)  # ciclo 12
        self.assertIn("'/static/capybara-beta.css?v=beta350'", SW)
        self.assertIn("i18n/en.js?v=beta350", HTML)
        self.assertIn("'/static/i18n/en.js?v=beta350'", SW)
        self.assertIn("skins/${skin}/wN.svg?v=beta350", SW)
        self.assertIn("${safePiece}.svg?v=beta350", HTML)
        self.assertIn("?v=beta350`;  // Ciclo 15: capas refeitas", HTML)
        self.assertIn("frames/frame_sakura.svg?v=beta350", CSS)
        for name in MOLDURAS_REFEITAS:
            # ciclo 12: marble refeita de novo sobe p/ beta344
            sufixo = "beta350"  # Beta 350: cache uniforme renumerado
            self.assertIn(f"frames/{name}.svg?v={sufixo}", CSS, name)
            self.assertIn(f"'{name}'", SW, name)
        self.assertIn("/static/stickers/rei.svg?v=beta350", HTML)
        self.assertIn("minerals/mineral_${id}.svg?v=beta350", HTML)
        self.assertIn("minerals/mineral_${id}.svg?v=beta350", SW)
        # nao tocados seguem no sufixo deles (sem bump global)
        self.assertIn("frames/frame_junina.svg?v=beta350", CSS)
        self.assertIn("'/static/frames/frame_junina.svg?v=beta350'", SW)
        self.assertIn("capybara-beta.js?v=beta350", HTML)
        self.assertIn("empty/empty_${id}.svg?v=beta350", SW)
        # precache: conjunto novo entra (capa+moldura+par da skin),
        # as 13 capas antigas fora NAO entram por conta propria e o
        # teto de runtime 270 na Beta 350 (shell cresceu).
        start = SW.index("const APP_SHELL")
        shell = SW[start:SW.index("\n];", start)]
        self.assertIn("'banner_sakura'", shell)
        self.assertIn("'frame_sakura'", shell)
        self.assertIn("'sakura'", shell)
        for banner in FORA_PRECACHE:
            self.assertNotIn(f"'{banner}'", shell, banner)
        self.assertIn("const RUNTIME_CACHE_LIMIT = 220;", SW)


if __name__ == "__main__":
    unittest.main()
