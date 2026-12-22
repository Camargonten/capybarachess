"""Ciclo 8 (arte): conjunto Festa Junina + P1 fracos refeitos.

So leitura de arquivos e constantes (sem Flask/banco/rede):
preco duplo exato back=front (90 camarcoins = 1 pentacoin),
nomes nos 10 idiomas, cache beta344 coerente nos assets
tocados (ciclo 9: CSS/i18n/capas/skins sobem p/ beta344 e a
uniao i18n vai a 1603 com os nomes Sakura; junina/avatares
seguem c8), precache do conjunto novo sem precachear as 13 capas
antigas (decisao pendente) e sem estourar o teto de runtime
(220), diploma lendario com coroa grande + louros, e os
redesenhos sem <text>/sem carinha que apaga o tipo da peca.
Inventario fechado geral segue em test_ciclo7_arte (delta c8).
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

JUNINA = {"frame_junina": (450, 5, "Moldura Festa Junina"),
          "banner_junina": (540, 6, "Capa Festa Junina"),
          "skin_junina": (630, 7, "Peças Festa Junina")}
LANGS = ["en", "es", "fr", "de", "ru", "hi", "zh", "uk", "tr", "ar"]
# secoes i18n apos +3 nomes junina (additional) sobre o ciclo 8 front
I18N_SECTIONS = {
    "en": (321, 223, 1165), "es": (321, 223, 1165),
    "fr": (321, 223, 1165), "de": (22, 534, 1165),
    "ru": (22, 534, 1165), "hi": (22, 534, 1165),
    "zh": (23, 1649, 37), "uk": (23, 1649, 37),
    "tr": (23, 1649, 37), "ar": (23, 1649, 37)}  # ciclo 9: +3 Sakura
AVATARES_REFEITOS = ["capivara_do_grau", "dama_da_lagoa", "relampago_do_tabuleiro",
                     "dama_de_cristal", "rainha_da_lagoa", "grilo_do_tabuleiro", "dill",
                     "capivara_alegre", "capivara_veloz", "mito_da_lagoa", "rei_da_lagoa", "javali_de_ataque",
                     "alienigena_do_tabuleiro", "fish", "anonimus"]
# as 13 capas fora do precache (decisao pendente, ciclo 7 final)
FORA_PRECACHE = {"banner_knight", "banner_bishop",
                 "banner_queen", "banner_check", "banner_knights",
                 "banner_capyking", "banner_memes", "banner_galaxy",
                 "banner_divine", "banner_rio", "banner_pantanal",
                 "banner_cafe", "banner_carnaval"}


class Ciclo8ArteTest(unittest.TestCase):
    def test_1_junina_preco_duplo_back_front_exato(self):
        for item, (camar, penta, nome) in JUNINA.items():
            self.assertEqual(SHOP_ITEMS[item], camar, item)
            self.assertEqual(PENTACOIN_ITEMS[item], penta, item)
            self.assertEqual(camar, penta * 90, item)
            self.assertEqual(DUAL_PRICE_ITEM_NAMES[item], nome, item)
            self.assertIn(f"['{item}', '{nome}', {camar}]", HTML)
            self.assertIn(f"['{item}',{penta}]", HTML)
            self.assertIn(f"'{item}'", HTML.split("const DUAL_PRICE_ITEMS = new Set([")[1]
                          .split("]);")[0])
        self.assertIn("banner_junina: 'banners/banner_junina.svg'", HTML)
        self.assertIn("'frame_junina'", HTML.split("FRAME_IDS")[1]
                      .split("]);")[0])
        self.assertIn("'junina'", HTML.split("PIECE_SKIN_FOLDERS")[1]
                      .split("]);")[0])
        self.assertIn(".frame-frame_junina::after", CSS)

    def test_2_junina_nomes_10_idiomas_uniao_1603(self):  # ciclo 9: +3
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
            self.assertEqual(len(union), 1676, lang)  # Beta 345: +6 frases do redesign  # ciclo 9 Sakura
            for _item, (_c, _p, nome) in JUNINA.items():
                self.assertIn(nome, data["additional"], (lang, nome))
                self.assertTrue(data["additional"][nome].strip(),
                                (lang, nome))

    def test_3_p1_refeitos_leves_sem_texto(self):
        # capas de missao/memes: cena nova, meta da casa <= 6 KB
        for name in ("banner_capyking", "banner_divine",
                     "banner_memes", "banner_junina"):
            path = STATIC / "banners" / f"{name}.svg"
            self.assertLessEqual(path.stat().st_size, 6000, name)
            self.assertNotIn("<text", path.read_text(encoding="utf-8"),
                             name)
        # moldura junina dentro do teto das molduras; skin leve
        self.assertLessEqual(
            (STATIC / "frames" / "frame_junina.svg").stat().st_size, 2457)
        skin = sorted((STATIC / "skins" / "junina").glob("*.svg"))
        self.assertEqual(len(skin), 12)
        self.assertLessEqual(sum(p.stat().st_size for p in skin), 25908)
        for path in skin:
            self.assertLessEqual(path.stat().st_size, 3161, path.name)
        # skin meme: sem a carinha de tela cheia que apagava o tipo
        for path in sorted((STATIC / "skins" / "meme").glob("*.svg")):
            text = path.read_text(encoding="utf-8")
            self.assertNotIn('r="20"', text, path.name)
            self.assertLessEqual(path.stat().st_size, 1700, path.name)
        # avatares refeitos: nenhum <text> ilegivel
        for name in AVATARES_REFEITOS:
            text = (STATIC / "avatars" / f"{name}.svg").read_text(
                encoding="utf-8")
            self.assertNotIn("<text", text, name)

    def test_4_cache_c8_coerente_e_precache_sem_estourar(self):
        # ciclo 10: CSS/skins/capas sobem p/ beta344
        # (template=SW); moldura junina e avatares do ciclo 8
        # seguem beta344.
        self.assertIn("capybara-beta.css?v=beta351", HTML)  # ciclo 12
        self.assertIn("'/static/capybara-beta.css?v=beta351'", SW)
        self.assertIn("skins/${skin}/wN.svg?v=beta351", SW)
        self.assertIn("${safePiece}.svg?v=beta351", HTML)
        self.assertIn("?v=beta351`;  // Ciclo 15: capas refeitas", HTML)
        self.assertIn("frames/frame_junina.svg?v=beta351", CSS)
        self.assertIn("'/static/frames/frame_junina.svg?v=beta351'", SW)
        self.assertIn("${BONUS_BOT_AVATARS[num]}.svg?v=beta351", HTML)
        for name in ("dill", "anonimus", "fish", "rei_da_lagoa"):
            self.assertIn(f"/static/avatars/{name}.svg?v=beta351", HTML)
        # precache: conjunto novo entra (capa+moldura+par da skin),
        # as 13 capas antigas fora NAO entram por conta propria e o
        # teto de runtime segue 220.
        start = SW.index("const APP_SHELL")
        shell = SW[start:SW.index("\n];", start)]
        self.assertIn("'banner_junina'", shell)
        self.assertIn("'junina'", shell)
        for banner in FORA_PRECACHE:
            self.assertNotIn(f"'{banner}'", shell, banner)
        self.assertIn("const RUNTIME_CACHE_LIMIT = 220;", SW)

    def test_5_diploma_lendario_coroa_grande_com_louros(self):
        seg = HTML[HTML.index("function diplomaIconHtml"):]
        seg = seg[:seg.index("\n        }")]
        self.assertIn("rarity === 'lendario'", seg)
        # coroa grande (largura ~13 no viewBox 24) + louros + selo
        self.assertIn("M5.6 16.6L6.9 7.4l3.6 3.2L12 5.2", seg)
        self.assertEqual(seg.count("<ellipse"), 10)  # 5 folhas/lado
        self.assertIn('fill="#dc2626"', seg)
        # demais raridades intactas (documento + estrela/gema/selo)
        self.assertIn("M7 3h8l4 4v13", seg)
        self.assertIn("raro:", seg)
        self.assertIn("epico:", seg)


if __name__ == "__main__":
    unittest.main()
