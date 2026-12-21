"""Ciclo 10 (arte): resto fraco refeito, sem item novo.

Redesenho nos mesmos arquivos (catalogo 95, i18n 1603 e precache
150 intactos; precachear knight/galaxy segue decisao do Gabriel):
motivo em pattern dentro da silhueta nas 10 skins penta (120
pecas, fundo gigante removido, 1 brilho animado), 6 capas com
cena (galaxy/knight/queen/penta_ocean/penta_ember/bishop) e 6
molduras penta com motivo fora do rosto. Cache beta344 so nos
tocados (CSS/capas/skins/molduras penta refeitas; i18n, studies,
rei e minerais seguem c9).

Buracos do QA (ciclo10-audit-qa secao 4) travados aqui: parse
dos 3 scripts inline do template + node --check no sw.js,
inventario exato de sufixos de cache nos 3 arquivos (nenhum
asset com dois sufixos; pega a 2a lista de banners do SW velha),
marcador de motivo e <animate> exato nas pecas penta, SVG
integro (ids unicos, url(#) resolvido, sem script/href externo)
e pesos apertados do refeito.
"""
import collections
import pathlib
import re
import shutil
import subprocess
import tempfile
import unittest

ROOT = pathlib.Path(__file__).resolve().parent.parent
STATIC = ROOT / "static"
HTML = (ROOT / "templates" / "index.html" / "index.html").read_text(
    encoding="utf-8")
SW = (STATIC / "sw.js").read_text(encoding="utf-8")
CSS = (STATIC / "capybara-beta.css").read_text(encoding="utf-8")

CAPAS_REFEITAS = ["banner_galaxy", "banner_knight", "banner_queen",
                  "banner_penta_ocean", "banner_penta_ember",
                  "banner_bishop"]
MOLDURAS_REFEITAS = ["frame_penta_prism", "frame_penta_void",
                     "frame_penta_storm", "frame_penta_bloom",
                     "frame_penta_ember", "frame_penta_aurora"]
# marcador do motivo no pattern de cada skin penta (brancas/pretas)
MOTIVO_PENTA = {
    "penta_prism": ("#db2777", "#f0abfc"),
    "penta_void": ("#5b21b6", "#c4b5fd"),
    "penta_nebula": ("#c026d3", "#f0abfc"),
    "penta_storm": ("#b45309", "#fde047"),
    "penta_aurora": ("#059669", "#4ade80"),
    "penta_solar": ("#d97706", "#fbbf24"),
    "penta_ocean": ("#0369a1", "#7dd3fc"),
    "penta_ember": ("#c2410c", "#fb923c"),
    "penta_frost": ("#0369a1", "#bae6fd"),
    "penta_bloom": ("#db2777", "#f9a8d4"),
}
# assinatura do fundo gigante antigo: nao volta
FUNDO_GIGANTE = {
    "penta_prism": 'd="M22 3 L41 38 H3 Z"',
    "penta_void": 'd="M6 38 Q2 14 22 6',
    "penta_nebula": 'r="19" fill="none" stroke="#e879f9"',
    "penta_storm": 'd="M27 2 L12 25 H21',
    "penta_aurora": 'd="M2 14 Q14 2 24 10',
    "penta_solar": 'd="M22 22 L2 14 L8 6 Z"',
    "penta_ocean": 'd="M0 34 Q8 27 16 34',
    "penta_ember": 'd="M22 44 Q6 34 10 18',
    "penta_frost": 'd="M22 2 V42 M5 12 L39 32',
    "penta_bloom": '<circle cx="22" cy="8" r="6"/>',
}
FORA_PRECACHE = {"banner_knight", "banner_bishop",
                 "banner_queen", "banner_check", "banner_knights",
                 "banner_capyking", "banner_memes", "banner_galaxy",
                 "banner_divine", "banner_rio", "banner_pantanal",
                 "banner_cafe", "banner_carnaval"}


def refeitos():
    for skin in MOTIVO_PENTA:
        yield from sorted((STATIC / "skins" / skin).glob("*.svg"))
    for name in CAPAS_REFEITAS:
        yield STATIC / "banners" / f"{name}.svg"
    for name in MOLDURAS_REFEITAS:
        yield STATIC / "frames" / f"{name}.svg"


class Ciclo10ArteTest(unittest.TestCase):
    def test_1_parse_scripts_inline_e_sw(self):
        # a regressao do ciclo 9 (boot quebrado) nao pode voltar
        # calada: exatamente 3 inline, todos parseiam; sw.js idem.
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
            # nenhuma URL com dois sufixos
            self.assertIsNone(
                re.search(r"\?v=beta346c?\d*[^'\"\s]*\?v=", texto),
                nome)
            for asset, sufixo in tokens:
                if "${" not in asset:
                    concreto.setdefault(asset, set()).add(sufixo)
        # mesmo asset concreto, mesmo sufixo nos tres arquivos
        for asset, sufixos in concreto.items():
            self.assertEqual(len(sufixos), 1, (asset, sufixos))
        # ciclo 12: CSS/capas sobem p/ c12 (as DUAS listas de
        # banners do SW); skins e as 6 molduras do ciclo 10 ficam c10
        self.assertEqual(SW.count(
            ".map(id => `/static/banners/${id}.svg?v=beta346`)"), 2)
        self.assertIn("capybara-beta.css?v=beta346", HTML)
        self.assertIn("'/static/capybara-beta.css?v=beta346'", SW)
        self.assertIn("${safePiece}.svg?v=beta346", HTML)
        self.assertIn("?v=beta346`;  // Ciclo 15: capas refeitas",
                      HTML)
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
        # nao tocados seguem c9: i18n/studies/rei/minerais
        for literal in ("i18n/en.js?v=beta346",
                        "capybara-studies.js?v=beta346",
                        "stickers/rei.svg?v=beta346",
                        "minerals/mineral_${id}.svg?v=beta346"):
            self.assertIn(literal, HTML, literal)
        self.assertIn("'/static/i18n/en.js?v=beta346'", SW)
        self.assertIn("minerals/mineral_${id}.svg?v=beta346", SW)
        # precache nao muda de contagem nem ganha as 13 antigas
        start = SW.index("const APP_SHELL")
        shell = SW[start:SW.index("\n];", start)]
        for banner in FORA_PRECACHE:
            self.assertNotIn(f"'{banner}'", shell, banner)
        self.assertIn("const RUNTIME_CACHE_LIMIT = 220;", SW)

    def test_3_motivo_penta_sem_fundo_gigante(self):
        for skin, (marca_w, marca_b) in MOTIVO_PENTA.items():
            pecas = sorted((STATIC / "skins" / skin).glob("*.svg"))
            self.assertEqual(len(pecas), 12, skin)
            # tetos da auditoria: total e peca
            self.assertLessEqual(
                sum(p.stat().st_size for p in pecas), 26000, skin)
            for path in pecas:
                text = path.read_text(encoding="utf-8")
                self.assertLessEqual(path.stat().st_size, 3200,
                                     str(path))
                pattern = re.search(r'<pattern id="p".*?</pattern>',
                                    text, re.S).group(0)
                marca = (marca_w if path.name.startswith("w")
                         else marca_b)
                self.assertIn(marca, pattern, str(path))
                self.assertIn("url(#p)", text, str(path))
                # fundo gigante fora; sobra 1 brilho animado
                self.assertNotIn(FUNDO_GIGANTE[skin], text, str(path))
                self.assertEqual(text.count("<animate"), 1,
                                 str(path))
        # contraste: storm branca legivel na casa clara, void
        # preta clareada p/ a escama aparecer
        storm_w = (STATIC / "skins" / "penta_storm" / "wK.svg") \
            .read_text(encoding="utf-8")
        self.assertIn('stop-color="#eab308"', storm_w)
        self.assertNotIn("#fde047", storm_w.split("</defs>")[0]
                         .split("<pattern")[0])
        void_b = (STATIC / "skins" / "penta_void" / "bK.svg") \
            .read_text(encoding="utf-8")
        self.assertIn('stop-color="#3b1470"', void_b)
        self.assertNotIn('stop-color="#170b2e"', void_b)
        self.assertNotIn('stop-color="#000000"', void_b)

    def test_4_svg_integro_e_pesos_do_refeito(self):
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
        for name in CAPAS_REFEITAS:
            path = STATIC / "banners" / f"{name}.svg"
            self.assertLessEqual(path.stat().st_size, 6000, name)
            # assinatura mantida (gate 61 originais nao muda)
            self.assertIn("<dc:creator>Capybara Chess</dc:creator>",
                          path.read_text(encoding="utf-8"), name)
        for name in MOLDURAS_REFEITAS:
            path = STATIC / "frames" / f"{name}.svg"
            self.assertLessEqual(path.stat().st_size, 2108, name)
            self.assertIn("<dc:creator>Capybara Chess</dc:creator>",
                          path.read_text(encoding="utf-8"), name)


if __name__ == "__main__":
    unittest.main()
