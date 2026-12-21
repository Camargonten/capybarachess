"""Ciclo 11 (arte): resto penta refeito, sem item novo.

As 4 molduras penta que faltavam (nebula/ocean/frost/solar)
redesenhadas no padrao do ciclo 10 (motivo nos cantos/laterais
baixas/base, centro do rosto r=41 livre, laterais espelhadas ou
variadas), as 4 capas P1 da auditoria com cena propria
(penta_nebula/penta_frost/penta_solar/estacoes: esquerda escura
p/ o nome, sujeito a direita) e o gerador velho aposentado.
Catalogo 95, i18n 1603 e precache 150 intactos. Cache
beta344 so nos tocados (CSS, URL de capas nas duas listas
do SW e as 4 molduras; skins seguem c10, i18n/studies/rei/
minerais c9).

O gerador scripts/generate_penta_art.py foi apagado de
proposito: gerava capas 800x240 sem assinatura e skins com o
emblema gigante que o ciclo 10 removeu (130/130 arquivos
divergentes do atual) -- rodar de um ZIP antigo regride a arte
calado. Esta suite trava a ausencia.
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

MOLDURAS_REFEITAS = ["frame_penta_nebula", "frame_penta_ocean",
                     "frame_penta_frost", "frame_penta_solar"]
CAPAS_REFEITAS = ["banner_penta_nebula", "banner_penta_frost",
                  "banner_penta_solar", "banner_estacoes"]
FORA_PRECACHE = {"banner_knight", "banner_bishop",
                 "banner_queen", "banner_check", "banner_knights",
                 "banner_capyking", "banner_memes", "banner_galaxy",
                 "banner_divine", "banner_rio", "banner_pantanal",
                 "banner_cafe", "banner_carnaval"}


def refeitos():
    for name in MOLDURAS_REFEITAS:
        yield STATIC / "frames" / f"{name}.svg"
    for name in CAPAS_REFEITAS:
        yield STATIC / "banners" / f"{name}.svg"


class Ciclo11ArteTest(unittest.TestCase):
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

    def test_2_inventario_exato_de_cache(self):
        esperado = {
            # Mescla 344: cache uniforme beta344 (soma dos pins antigos).
            "tpl": (HTML, {"beta345": 68}),
            "sw": (SW, {"beta345": 26}),
            "css": (CSS, {"beta345": 26}),
        }
        concreto = {}
        for nome, (texto, contagem) in esperado.items():
            tokens = re.findall(
                r"([A-Za-z0-9_/${}.-]+)\?v=(beta\d+)", texto)
            self.assertEqual(
                dict(collections.Counter(v for _a, v in tokens)),
                contagem, nome)
            self.assertIsNone(
                re.search(r"\?v=beta346c?\d*[^'\"\s]*\?v=", texto),
                nome)
            for asset, sufixo in tokens:
                if "${" not in asset:
                    concreto.setdefault(asset, set()).add(sufixo)
        for asset, sufixos in concreto.items():
            self.assertEqual(len(sufixos), 1, (asset, sufixos))
        # ciclo 12: CSS/capas sobem p/ c12 (as DUAS listas de
        # banners); as 4 molduras deste ciclo ficam c11, skins c10
        self.assertEqual(SW.count(
            ".map(id => `/static/banners/${id}.svg?v=beta346`)"), 2)
        self.assertIn("capybara-beta.css?v=beta346", HTML)
        self.assertIn("'/static/capybara-beta.css?v=beta346'", SW)
        self.assertIn("?v=beta346`;  // Ciclo 15: capas refeitas",
                      HTML)
        self.assertIn("${safePiece}.svg?v=beta346", HTML)
        self.assertIn("skins/${skin}/wN.svg?v=beta346", SW)
        frames_css = {}
        for name, sufixo in re.findall(
                r"frames/(frame_[a-z0-9_]+)\.svg\?v=(beta\d+)",
                CSS):
            frames_css.setdefault(sufixo, set()).add(name)
        # Mescla 344: todas as 26 molduras no cache uniforme.
        self.assertEqual(set(frames_css), {"beta345"})
        self.assertEqual(len(frames_css["beta345"]), 26)
        self.assertTrue(set(MOLDURAS_REFEITAS) <= frames_css["beta345"])
        self.assertIn("frame_junina", frames_css["beta345"])
        # nao tocados seguem no sufixo deles
        for literal in ("i18n/en.js?v=beta346",
                        "capybara-studies.js?v=beta346",
                        "stickers/rei.svg?v=beta346",
                        "minerals/mineral_${id}.svg?v=beta346"):
            self.assertIn(literal, HTML, literal)
        self.assertIn("'/static/i18n/en.js?v=beta346'", SW)
        # precache nao muda de contagem nem ganha as 13 antigas
        start = SW.index("const APP_SHELL")
        shell = SW[start:SW.index("\n];", start)]
        for banner in FORA_PRECACHE:
            self.assertNotIn(f"'{banner}'", shell, banner)
        for name in MOLDURAS_REFEITAS + CAPAS_REFEITAS:
            self.assertIn(f"'{name}'", shell, name)
        self.assertIn("const RUNTIME_CACHE_LIMIT = 220;", SW)

    def test_3_molduras_sem_motivo_no_topo(self):
        for name in MOLDURAS_REFEITAS:
            path = STATIC / "frames" / f"{name}.svg"
            text = path.read_text(encoding="utf-8")
            # teto da auditoria p/ as 4 (classe 2267 desde o ciclo 12)
            self.assertLessEqual(path.stat().st_size, 1900, name)
            self.assertEqual(ET.parse(path).getroot().get("viewBox"),
                             "0 0 100 100", name)
            self.assertIn("<dc:creator>Capybara Chess</dc:creator>",
                          text, name)
            self.assertIn("Centro transparente r=41; motivo nos "
                          "cantos/laterais/base", text, name)
            # o grupo do motivo no topo-centro nao volta
            self.assertNotIn("translate(9 10) scale(0.82)", text, name)
            self.assertNotIn("motivo no topo", text, name)

    def test_4_capas_e_gerador_aposentado(self):
        for name in CAPAS_REFEITAS:
            path = STATIC / "banners" / f"{name}.svg"
            self.assertLessEqual(path.stat().st_size, 6000, name)
            self.assertEqual(ET.parse(path).getroot().get("viewBox"),
                             "0 0 600 200", name)
            self.assertIn("<dc:creator>Capybara Chess</dc:creator>",
                          path.read_text(encoding="utf-8"), name)
        # gerador velho aposentado (ver docstring): ausencia travada
        self.assertFalse(
            (ROOT / "scripts" / "generate_penta_art.py").exists())
        # formato morto 800x240 nao volta em capa nenhuma
        for path in (STATIC / "banners").glob("*.svg"):
            self.assertNotIn('viewBox="0 0 800 240"',
                             path.read_text(encoding="utf-8"),
                             path.name)

    def test_5_svg_integro_sem_emoji(self):
        for path in refeitos():
            text = path.read_text(encoding="utf-8")
            ids = re.findall(r'\bid="([^"]+)"', text)
            self.assertEqual(len(ids), len(set(ids)),
                             f"id duplicado: {path}")
            for ref in re.findall(r"url\(#([^)]+)\)", text):
                self.assertIn(ref, ids, f"url(#{ref}) orfao: {path}")
            self.assertIsNone(re.search(
                r"<script|<foreignObject|\son\w+\s*=|"
                r'href\s*=\s*"https?:', text, re.I), str(path))
            self.assertNotIn("<text", text, str(path))
            self.assertEqual(
                [c for c in text if ord(c) >= 0x1F000], [],
                str(path))


if __name__ == "__main__":
    unittest.main()
