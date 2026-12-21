"""Ciclo 15 (arte): capas grandmaster/penta_aurora/galaxy (P5).

Fecha o P5 da auditoria de arte do ciclo 15: grandmaster com
conjunto ~30% maior (dama alta + capivara de oculos ao lado,
relogio e pilha de livros, biblioteca em silhueta calma a
esquerda e luminaria no centro-alto); penta_aurora so com
micro-polimento de carona (xadrez fora do rosto, reflexo da
aurora/coroa na agua, espuma no pescoco, dentinho junto do
focinho, sem refazer a cena); galaxy com nebulosa calma a
esquerda e constelacao menor no centro-alto. Sem item novo:
catalogo 95, precache 150 (grandmaster/aurora dentro, galaxy
segue entre as 13 fora) e teto da classe 5992 intactos. Bump
beta344 so na classe de capas (template + duas listas de
banners do SW; CSS/molduras seguem c12, skins c10), com o
inventario exato travado aqui; pins da familia beta344 fora
da arte listados p/ integracao re-travar so no delta.
"""
import collections
import pathlib
import re
import shutil
import subprocess
import tempfile
import unittest
import xml.etree.ElementTree as ET

ROOT = pathlib.Path(__file__).resolve().parent.parent
STATIC = ROOT / "static"
HTML = (ROOT / "templates" / "index.html" / "index.html").read_text(
    encoding="utf-8")
SW = (STATIC / "sw.js").read_text(encoding="utf-8")
CSS = (STATIC / "capybara-beta.css").read_text(encoding="utf-8")

# tetos por peca da auditoria ciclo 15 (classe segue 5992)
CAPAS = {
    "banner_grandmaster": (5600, "Capa Grande Mestre"),
    "banner_penta_aurora": (5700, "Capa Capivara Aurora"),
    "banner_galaxy": (4200, "Galáxia"),
}
FORA_PRECACHE = {"banner_knight", "banner_bishop",
                 "banner_queen", "banner_check", "banner_knights",
                 "banner_capyking", "banner_memes", "banner_galaxy",
                 "banner_divine", "banner_rio", "banner_pantanal",
                 "banner_cafe", "banner_carnaval"}


class Ciclo15ArteTest(unittest.TestCase):
    def test_1_parse_scripts_inline_e_sw(self):
        inline = [body for attrs, body in re.findall(
            r"<script([^>]*)>(.*?)</script>", HTML, re.S)
            if "src=" not in attrs]
        self.assertEqual(len(inline), 3)
        node = shutil.which("node")
        if not node:
            self.skipTest("node ausente")
        with tempfile.TemporaryDirectory() as tmp:
            for i, body in enumerate(inline):
                path = pathlib.Path(tmp) / f"inline{i}.js"
                path.write_text(body, encoding="utf-8")
                proc = subprocess.run([node, "--check", str(path)],
                                      capture_output=True, text=True)
                self.assertEqual(proc.returncode, 0,
                                 f"inline {i}: {proc.stderr[:400]}")
        proc = subprocess.run([node, "--check", str(STATIC / "sw.js")],
                              capture_output=True, text=True)
        self.assertEqual(proc.returncode, 0, proc.stderr[:400])

    def test_2_precache_intacto(self):
        start = SW.index("const APP_SHELL")
        shell = SW[start:SW.index("\n];", start)]
        self.assertEqual(len(FORA_PRECACHE), 13)
        for banner in FORA_PRECACHE:
            self.assertNotIn(f"'{banner}'", shell, banner)
        self.assertIn("'banner_grandmaster'", shell)
        self.assertIn("'banner_penta_aurora'", shell)
        self.assertIn("const RUNTIME_CACHE_LIMIT = 220;", SW)

    def test_3_capas_peso_viewbox_acessivel(self):
        for name, (teto, label) in CAPAS.items():
            path = STATIC / "banners" / f"{name}.svg"
            self.assertLessEqual(path.stat().st_size, teto, name)
            self.assertLessEqual(path.stat().st_size, 5900, name)
            root = ET.parse(path).getroot()
            self.assertEqual(root.get("viewBox"), "0 0 600 200", name)
            self.assertEqual(root.get("role"), "img", name)
            self.assertEqual(root.get("aria-label"), label, name)
            self.assertIn("<dc:creator>Capybara Chess</dc:creator>",
                          path.read_text(encoding="utf-8"), name)

    def test_4_classe_nao_sobe(self):
        capas = list((STATIC / "banners").glob("*.svg"))
        self.assertEqual(len(capas), 34)
        self.assertLessEqual(
            max(p.stat().st_size for p in capas), 5992)

    def test_5_svg_integro_sem_emoji(self):
        for name in CAPAS:
            path = STATIC / "banners" / f"{name}.svg"
            text = path.read_text(encoding="utf-8")
            ids = re.findall(r'\bid="([^"]+)"', text)
            self.assertEqual(len(ids), len(set(ids)),
                             f"id duplicado: {path}")
            for ref in re.findall(r"url\(#([^)]+)\)", text):
                self.assertIn(ref, ids, f"url(#{ref}) orfao: {path}")
            for ref in re.findall(r'href="#([^"]+)"', text):
                self.assertIn(ref, ids, f"href(#{ref}) orfao: {path}")
            self.assertIsNone(re.search(
                r"<script|<foreignObject|\son\w+\s*=|"
                r'href\s*=\s*"https?:', text, re.I), str(path))
            self.assertNotIn("<text", text, str(path))
            self.assertEqual(
                [c for c in text if ord(c) >= 0x1F000], [],
                str(path))

    def test_6_inventario_cache_c15_exato(self):
        # Ciclo 15: so as capas sobem p/ c15 (template 1 + duas
        # listas de banners do SW); CSS/molduras c12, skins c10,
        # penta c11, demais intactos, sem >= e sem asset com dois
        # sufixos (inventario exato por arquivo).
        esperado = {
            # Mescla 344: cache uniforme beta344 (soma dos pins antigos).
            "tpl": (HTML, {"beta345": 68}),
            "sw": (SW, {"beta345": 26}),
            "css": (CSS, {"beta345": 26}),
        }
        for nome, (texto, contagem) in esperado.items():
            tokens = re.findall(
                r"([A-Za-z0-9_/${}.-]+)\?v=(beta\d+)", texto)
            self.assertEqual(
                dict(collections.Counter(v for _a, v in tokens)),
                contagem, nome)
            por_asset = {}
            for asset, versao in tokens:
                if "${" not in asset:
                    por_asset.setdefault(asset, set()).add(versao)
            self.assertEqual(
                {a: v for a, v in por_asset.items() if len(v) > 1},
                {}, nome)
        self.assertEqual(SW.count(
            ".map(id => `/static/banners/${id}.svg?v=beta346`)"), 2)
        self.assertIn("?v=beta346`;  // Ciclo 15: capas refeitas",
                      HTML)
        self.assertIn("capybara-beta.css?v=beta346", HTML)
        self.assertIn("'/static/capybara-beta.css?v=beta346'", SW)
        self.assertEqual(SW.count(
            ".map(id => `/static/frames/${id}.svg?v=beta346`)"), 4)
        self.assertIn("${safePiece}.svg?v=beta346", HTML)


if __name__ == "__main__":
    unittest.main()
