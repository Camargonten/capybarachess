"""Beta 295: arte premium lendaria (pedido do Gabriel).

Cada capa premium e uma cena SVG animada propria (nada de
gradiente + letra P recolorido): capivara sob aurora, galaxia,
rei coroado, peixe Fish, fogo/gelo, blitz gelido, bullet,
dragao, triangulo das Bermudas e tempestade. Cada skin premium
ganha pasta propria static/skins/penta_<tema>/ com as 12 pecas:
gradiente do tema, emblema atras da peca e brilhos animados --
conjuntos visualmente distintos, nao so cor.

Uso: python scripts/generate_penta_art.py (na raiz do projeto).
"""
import os
import re

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def banner(body, defs=''):
    return ('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 800 240">'
            f'<defs>{defs}</defs>{body}</svg>\n')


def grad(gid, stops, x2=1, y2=1):
    inner = ''.join(
        f'<stop offset="{o}" stop-color="{c}"/>' for o, c in stops)
    return (f'<linearGradient id="{gid}" x1="0" y1="0" x2="{x2}" '
            f'y2="{y2}">{inner}</linearGradient>')


def stars(n, seed=7):
    out = []
    x = seed
    for i in range(n):
        x = (x * 37 + 53) % 780 + 10
        y = (x * 13 + i * 29) % 150 + 8
        r = 1.4 + (i % 3)
        out.append(
            f'<circle cx="{x}" cy="{y}" r="{r}" fill="#fff">'
            f'<animate attributeName="opacity" values="1;.25;1" '
            f'dur="{2 + i % 4}s" repeatCount="indefinite"/></circle>')
    return ''.join(out)


BANNERS = {}

# aurora -> Capivara sob a aurora (lendaria da casa)
BANNERS['banner_penta_aurora'] = banner(
    '<rect width="800" height="240" fill="url(#sky)"/>' + stars(26) +
    '<path d="M0 70 Q200 10 420 60 T800 30 V0 H0 Z" fill="#34d399" opacity=".45">'
    '<animate attributeName="d" values="M0 70 Q200 10 420 60 T800 30 V0 H0 Z;'
    'M0 95 Q220 35 440 85 T800 55 V0 H0 Z;M0 70 Q200 10 420 60 T800 30 V0 H0 Z" '
    'dur="7s" repeatCount="indefinite"/></path>'
    '<path d="M0 105 Q260 45 500 95 T800 70 V20 H0 Z" fill="#a78bfa" opacity=".35">'
    '<animate attributeName="opacity" values=".35;.6;.35" dur="5s" repeatCount="indefinite"/></path>'
    '<path d="M0 240 V190 Q260 150 520 185 T800 175 V240 Z" fill="#0b2e2a"/>'
    # capivara: corpo, cabeca, focinho, orelha, olho, coroa
    '<g transform="translate(-150 -62) scale(1.38)"><ellipse cx="400" cy="178" rx="95" ry="46" fill="#8a5a33"/>'
    '<ellipse cx="400" cy="168" rx="88" ry="40" fill="#a06a3c"/>'
    '<rect x="468" y="118" width="74" height="58" rx="24" fill="#a06a3c"/>'
    '<rect x="512" y="140" width="38" height="34" rx="14" fill="#7c4f2a"/>'
    '<circle cx="478" cy="116" r="11" fill="#7c4f2a"/><circle cx="478" cy="116" r="5" fill="#5d3a1e"/>'
    '<circle cx="500" cy="140" r="5" fill="#1c1005"/>'
    '<circle cx="538" cy="152" r="3.4" fill="#1c1005"/>'
    '<rect x="338" y="206" width="18" height="26" rx="7" fill="#7c4f2a"/>'
    '<rect x="448" y="206" width="18" height="26" rx="7" fill="#7c4f2a"/>'
    '<path d="M462 112 L470 88 L484 104 L498 84 L510 104 L524 90 L528 114 Z" fill="#facc15" stroke="#b45309" stroke-width="3">'
    '<animateTransform attributeName="transform" type="rotate" values="-3 495 105;3 495 105;-3 495 105" dur="4s" repeatCount="indefinite"/></path>'
    '<circle cx="484" cy="96" r="4" fill="#ef4444"/><circle cx="498" cy="92" r="4" fill="#38bdf8"/><circle cx="512" cy="98" r="4" fill="#34d399"/></g>',
    grad('sky', [(0, '#04121f'), (.6, '#0a2a3a'), (1, '#123f2e')]))

# nebula -> Galaxia com dama
BANNERS['banner_penta_nebula'] = banner(
    '<rect width="800" height="240" fill="url(#sky)"/>' + stars(40, 11) +
    '<g><animateTransform attributeName="transform" type="rotate" '
    'from="0 400 120" to="360 400 120" dur="60s" repeatCount="indefinite"/>'
    + ''.join(
        f'<ellipse cx="400" cy="120" rx="{60 + i * 34}" ry="{16 + i * 9}" '
        f'fill="none" stroke="{c}" stroke-width="{7 - i}" opacity="{.75 - i * .12}" '
        f'transform="rotate({-18 + i * 4} 400 120)"/>'
        for i, c in enumerate(['#f9a8d4', '#c084fc', '#818cf8', '#38bdf8', '#67e8f9']))
    + '</g><circle cx="400" cy="120" r="30" fill="url(#core)"/>'
    # dama coroada no centro da galaxia
    '<g transform="translate(-200 -62) scale(1.5)" fill="#fff7ed" stroke="#7c2d12" stroke-width="2.4">'
    '<path d="M372 148 L380 96 L396 122 L400 88 L404 122 L420 96 L428 148 Z"/>'
    '<rect x="368" y="148" width="64" height="12" rx="5"/></g>'
    '<circle cx="370" cy="76" r="6" fill="#facc15"><animate attributeName="r" values="6;8;6" dur="2s" repeatCount="indefinite"/></circle>'
    '<circle cx="400" cy="61" r="7" fill="#f472b6"><animate attributeName="r" values="7;9;7" dur="2.4s" repeatCount="indefinite"/></circle>'
    '<circle cx="430" cy="76" r="6" fill="#38bdf8"><animate attributeName="r" values="6;8;6" dur="2.8s" repeatCount="indefinite"/></circle>'
    '<circle cx="648" cy="66" r="24" fill="#f59e0b"/><ellipse cx="648" cy="66" rx="46" ry="11" fill="none" stroke="#fde68a" stroke-width="5" transform="rotate(-16 648 66)"/>',
    grad('sky', [(0, '#0b0620'), (1, '#2e1065')]) +
    '<radialGradient id="core"><stop offset="0" stop-color="#fff"/>'
    '<stop offset=".55" stop-color="#f9a8d4"/><stop offset="1" stop-color="#7c3aed" stop-opacity="0"/></radialGradient>')

# solar -> Rei coroado / sol nascente sobre castelo
rays = ''.join(
    f'<path d="M400 118 L{400 + dx} {118 + dy} L{400 + dx2} {118 + dy2} Z" fill="#fbbf24" opacity=".8"/>'
    for dx, dy, dx2, dy2 in [(-190, -60, -150, -95), (-120, -105, -80, -125),
                             (-30, -125, 10, -125), (60, -120, 100, -100),
                             (140, -90, 175, -55), (-215, 5, -185, -25),
                             (185, -20, 215, 10)])
BANNERS['banner_penta_solar'] = banner(
    '<rect width="800" height="240" fill="url(#sky)"/>' + rays +
    '<circle cx="400" cy="118" r="72" fill="url(#sun)">'
    '<animate attributeName="r" values="72;77;72" dur="4s" repeatCount="indefinite"/></circle>'
    '<path d="M330 96 L342 58 L368 84 L400 46 L432 84 L458 58 L470 96 Z" fill="#facc15" stroke="#92400e" stroke-width="4"/>'
    '<rect x="326" y="96" width="148" height="18" rx="7" fill="#eab308" stroke="#92400e" stroke-width="3"/>'
    '<circle cx="400" cy="105" r="7" fill="#dc2626"/><circle cx="360" cy="105" r="5" fill="#2563eb"/><circle cx="440" cy="105" r="5" fill="#059669"/>'
    '<path d="M0 240 V196 H120 V168 H170 V196 H300 V240 Z M500 240 V196 H630 V168 H680 V196 H800 V240 Z" fill="#451a03"/>'
    '<rect x="140" y="140" width="8" height="30" fill="#451a03"/><path d="M148 140 L182 149 L148 159 Z" fill="#dc2626">'
    '<animate attributeName="d" values="M148 140 L182 149 L148 159 Z;M148 140 L178 144 L148 159 Z;M148 140 L182 149 L148 159 Z" dur="1.6s" repeatCount="indefinite"/></path>',
    grad('sky', [(0, '#7c2d12'), (.55, '#c2410c'), (1, '#f59e0b')], y2=0) +
    '<radialGradient id="sun"><stop offset="0" stop-color="#fffbeb"/>'
    '<stop offset=".7" stop-color="#fde047"/><stop offset="1" stop-color="#f97316"/></radialGradient>')

# ocean -> Peixe Fish
BANNERS['banner_penta_ocean'] = banner(
    '<rect width="800" height="240" fill="url(#sea)"/>' +
    ''.join(f'<path d="M{-40 + i * 30} {34 + i * 42} Q120 {10 + i * 42} 280 {34 + i * 42} T640 {34 + i * 42} T1000 {34 + i * 42}" fill="none" stroke="#7dd3fc" stroke-width="4" opacity=".35">'
            f'<animateTransform attributeName="transform" type="translate" values="0 0;-60 0;0 0" dur="{5 + i}s" repeatCount="indefinite"/></path>'
            for i in range(4)) +
    '<g><animateTransform attributeName="transform" type="translate" values="0 0;26 -8;0 0" dur="5s" repeatCount="indefinite"/>'
    '<path d="M250 128 Q360 52 500 92 Q580 116 612 128 Q580 142 500 168 Q360 206 250 128 Z" fill="url(#fish)"/>'
    '<path d="M262 128 L176 74 Q196 128 176 184 Z" fill="#0369a1"/>'
    '<path d="M392 84 Q430 44 478 58 Q448 86 420 96 Z" fill="#0284c7"/>'
    '<path d="M420 150 Q452 186 492 182 Q458 152 436 142 Z" fill="#0284c7"/>'
    '<circle cx="548" cy="116" r="11" fill="#fff"/><circle cx="552" cy="116" r="5.5" fill="#082f49"/>'
    '<path d="M596 138 Q574 150 552 144" fill="none" stroke="#082f49" stroke-width="5" stroke-linecap="round"/>'
    '<path d="M470 92 Q446 128 470 166 M420 84 Q394 128 420 174 M368 84 Q344 128 368 172" fill="none" stroke="#bae6fd" stroke-width="6" opacity=".8"/></g>'
    + ''.join(f'<circle cx="{640 + i * 34}" cy="{190 - i * 8}" r="{5 + i * 2}" fill="none" stroke="#e0f2fe" stroke-width="3">'
              f'<animate attributeName="cy" values="{190 - i * 8};{70 - i * 6};{190 - i * 8}" dur="{3 + i}s" repeatCount="indefinite"/>'
              f'<animate attributeName="opacity" values=".9;.2;.9" dur="{3 + i}s" repeatCount="indefinite"/></circle>'
              for i in range(4)),
    grad('sea', [(0, '#082f49'), (1, '#0c4a6e')]) +
    grad('fish', [(0, '#38bdf8'), (.6, '#0284c7'), (1, '#075985')]))

# ember -> Fogo e gelo
BANNERS['banner_penta_ember'] = banner(
    '<rect width="400" height="240" fill="url(#fire)"/><rect x="400" width="400" height="240" fill="url(#ice)"/>'
    '<path d="M400 0 L386 60 L412 118 L390 178 L404 240 L428 240 L414 170 L436 112 L412 54 L424 0 Z" fill="#fff" opacity=".85"/>'
    '<g><animateTransform attributeName="transform" type="translate" values="0 0;0 -10;0 0" dur="2.2s" repeatCount="indefinite"/>'
    '<path d="M200 208 Q128 168 146 96 Q156 132 182 140 Q172 84 214 38 Q222 92 252 118 Q282 84 274 44 Q330 104 300 168 Q272 216 200 208 Z" fill="#f97316"/>'
    '<path d="M202 204 Q158 176 172 122 Q184 148 198 150 Q196 106 220 78 Q230 120 250 136 Q268 164 244 190 Q224 208 202 204 Z" fill="#facc15"/>'
    '<path d="M204 200 Q184 182 194 148 Q208 166 216 158 Q228 182 216 196 Q210 202 204 200 Z" fill="#fff7ed"/></g>'
    '<g stroke="#e0f2fe" stroke-width="9" stroke-linecap="round">'
    '<animateTransform attributeName="transform" type="rotate" values="0 600 122;24 600 122;0 600 122" dur="9s" repeatCount="indefinite"/>'
    '<path d="M600 34 V210 M524 78 L676 166 M676 78 L524 166"/>'
    '<path d="M600 34 L576 62 M600 34 L624 62 M600 210 L576 182 M600 210 L624 182" stroke-width="7"/></g>'
    '<circle cx="600" cy="122" r="17" fill="#bae6fd"/>',
    grad('fire', [(0, '#450a0a'), (1, '#9a3412')]) +
    grad('ice', [(0, '#0c4a6e'), (1, '#164e63')]))

# frost -> Blitz gelido (raio do blitz em cristal de gelo)
BANNERS['banner_penta_frost'] = banner(
    '<rect width="800" height="240" fill="url(#sky)"/>' + stars(18, 5) +
    ''.join(f'<path d="M{x} 240 L{x + 26} {240 - h} L{x + 52} 240 Z" fill="#7dd3fc" opacity="{op}"/>'
            for x, h, op in [(0, 90, .5), (90, 130, .65), (640, 140, .65),
                             (720, 95, .5), (180, 70, .4), (560, 72, .4)]) +
    '<path d="M438 14 L322 138 L392 138 L356 226 L492 92 L414 92 Z" fill="url(#bolt)" stroke="#fef9c3" stroke-width="4">'
    '<animate attributeName="opacity" values="1;.72;1;.88;1" dur="1.8s" repeatCount="indefinite"/></path>'
    '<circle cx="404" cy="120" r="86" fill="none" stroke="#bae6fd" stroke-width="4" opacity=".6">'
    '<animate attributeName="r" values="70;104;70" dur="2.6s" repeatCount="indefinite"/>'
    '<animate attributeName="opacity" values=".7;.1;.7" dur="2.6s" repeatCount="indefinite"/></circle>',
    grad('sky', [(0, '#082f49'), (1, '#155e75')]) +
    grad('bolt', [(0, '#fefce8'), (.6, '#facc15'), (1, '#f97316')]))

# prism -> Bullet (projetil + alvo)
BANNERS['banner_penta_prism'] = banner(
    '<rect width="800" height="240" fill="url(#sky)"/>' +
    ''.join(f'<rect x="{30 + i * 18}" y="{52 + (i % 5) * 34}" width="{130 - (i % 4) * 22}" height="7" rx="3.5" fill="#f0abfc" opacity="{.85 - (i % 5) * .13}">'
            f'<animateTransform attributeName="transform" type="translate" values="0 0;{70 + i * 6} 0;0 0" dur="{1.1 + i * .17}s" repeatCount="indefinite"/></rect>'
            for i in range(9)) +
    '<circle cx="650" cy="120" r="92" fill="#1e1b4b" stroke="#e879f9" stroke-width="6"/>'
    '<circle cx="650" cy="120" r="64" fill="none" stroke="#f0abfc" stroke-width="10"/>'
    '<circle cx="650" cy="120" r="38" fill="none" stroke="#fff" stroke-width="9"/>'
    '<circle cx="650" cy="120" r="15" fill="#dc2626"/>'
    '<g><animateTransform attributeName="transform" type="translate" values="-46 0;10 0;-46 0" dur="1.5s" repeatCount="indefinite"/>'
    '<path d="M300 104 H470 Q540 104 574 120 Q540 136 470 136 H300 Z" fill="url(#bullet)"/>'
    '<rect x="268" y="100" width="40" height="40" rx="7" fill="#b45309"/>'
    '<rect x="300" y="104" width="16" height="32" fill="#92400e"/></g>',
    grad('sky', [(0, '#170b2e'), (1, '#3b0764')]) +
    grad('bullet', [(0, '#fde68a'), (.7, '#f59e0b'), (1, '#fff7ed')], y2=0))

# void -> Dragao
BANNERS['banner_penta_void'] = banner(
    '<rect width="800" height="240" fill="url(#sky)"/>' + stars(22, 3) +
    '<circle cx="668" cy="58" r="34" fill="#e2e8f0"/><circle cx="654" cy="48" r="30" fill="#17102e"/>'
    '<path d="M0 240 V206 Q200 176 420 200 T800 192 V240 Z" fill="#12081f"/>'
    '<g><animateTransform attributeName="transform" type="translate" values="0 0;0 -9;0 0" dur="4s" repeatCount="indefinite"/>'
    # asa
    '<path d="M392 108 Q300 8 196 22 Q268 66 252 104 Q310 84 330 128 Q366 100 392 108 Z" fill="#4c1d95"/>'
    '<path d="M392 108 Q330 36 252 44 Q306 76 300 108 Q348 92 392 108 Z" fill="#6d28d9"/>'
    # corpo e pescoco
    '<path d="M300 196 Q330 118 430 104 Q520 92 566 62 L606 84 Q548 132 452 142 Q382 150 356 196 Z" fill="#312e81"/>'
    '<path d="M356 196 Q382 150 452 142 Q420 176 398 200 Z" fill="#4338ca"/>'
    # cabeca, chifres, olho, mandibula
    '<path d="M556 58 L634 66 L612 92 L650 96 L596 122 L548 104 Z" fill="#3730a3"/>'
    '<path d="M566 60 L540 22 L584 46 Z M596 62 L584 26 L616 52 Z" fill="#e2e8f0"/>'
    '<circle cx="588" cy="80" r="6" fill="#facc15"><animate attributeName="r" values="6;7.5;6" dur="1.6s" repeatCount="indefinite"/></circle>'
    '<path d="M612 94 L624 110 L634 96 L644 108 L650 96" fill="none" stroke="#fff" stroke-width="4"/>'
    # cauda com ponta
    '<path d="M306 192 Q214 200 150 168 Q224 160 292 164 Z" fill="#312e81"/>'
    '<path d="M150 168 L112 146 L126 178 L104 188 L146 190 Z" fill="#7c3aed"/>'
    # fogo da boca
    '<path d="M646 100 Q716 96 762 116 Q712 128 742 142 Q684 140 646 118 Z" fill="#f97316" opacity=".92">'
    '<animate attributeName="opacity" values=".92;.6;.92" dur="1.3s" repeatCount="indefinite"/></path>'
    '<path d="M648 108 Q700 108 726 120 Q690 128 652 120 Z" fill="#facc15"/></g>',
    grad('sky', [(0, '#0b0618'), (1, '#2a1454')]))

# bloom -> Triangulo das Bermudas
BANNERS['banner_penta_bloom'] = banner(
    '<rect width="800" height="240" fill="url(#sea)"/>' + stars(16, 9) +
    '<path d="M400 26 L596 206 H204 Z" fill="#22d3ee" opacity=".16"/>'
    '<path d="M400 26 L596 206 H204 Z" fill="none" stroke="#67e8f9" stroke-width="5" stroke-dasharray="16 10">'
    '<animate attributeName="stroke-dashoffset" values="0;-104" dur="3s" repeatCount="indefinite"/></path>'
    '<circle cx="400" cy="140" r="52" fill="none" stroke="#a5f3fc" stroke-width="5" opacity=".8">'
    '<animate attributeName="r" values="34;66;34" dur="3.4s" repeatCount="indefinite"/>'
    '<animate attributeName="opacity" values=".9;.15;.9" dur="3.4s" repeatCount="indefinite"/></circle>'
    # ilha com palmeira
    '<ellipse cx="400" cy="212" rx="120" ry="20" fill="#fde68a"/>'
    '<path d="M400 208 Q396 160 412 132" fill="none" stroke="#92400e" stroke-width="11" stroke-linecap="round"/>'
    '<path d="M412 132 Q372 104 336 118 M412 132 Q404 92 368 82 M412 132 Q446 98 486 108 M412 132 Q452 122 478 142" fill="none" stroke="#16a34a" stroke-width="10" stroke-linecap="round"/>'
    # aviao sumindo no portal
    '<g fill="#e2e8f0"><animateTransform attributeName="transform" type="translate" values="-30 8;34 -14;-30 8" dur="6s" repeatCount="indefinite"/>'
    '<animate attributeName="opacity" values="1;.35;1" dur="6s" repeatCount="indefinite"/>'
    '<path d="M250 84 L330 70 L356 60 L350 76 L386 82 L350 92 L342 108 L330 94 L262 98 Z"/></g>'
    + ''.join(f'<path d="M{i * 130} 226 Q{i * 130 + 34} 212 {i * 130 + 68} 226 T{i * 130 + 136} 226" fill="none" stroke="#7dd3fc" stroke-width="5" opacity=".7">'
              f'<animateTransform attributeName="transform" type="translate" values="0 0;-24 0;0 0" dur="{2.6 + i * .4}s" repeatCount="indefinite"/></path>'
              for i in range(7)),
    grad('sea', [(0, '#04263b'), (1, '#075985')]))

# storm -> Tempestade / trovao
BANNERS['banner_penta_storm'] = banner(
    '<rect width="800" height="240" fill="url(#sky)"/>' +
    ''.join(f'<line x1="{x}" y1="{y}" x2="{x - 16}" y2="{y + 44}" stroke="#93c5fd" stroke-width="4" stroke-linecap="round" opacity=".55">'
            f'<animateTransform attributeName="transform" type="translate" values="0 0;-30 90;0 0" dur="{.9 + (i % 4) * .23}s" repeatCount="indefinite"/></line>'
            for i, (x, y) in enumerate([(90, 90), (170, 120), (250, 84), (560, 92),
                                        (640, 126), (720, 88), (120, 160), (690, 164)])) +
    '<g fill="#334155"><ellipse cx="300" cy="72" rx="150" ry="46"/><ellipse cx="420" cy="56" rx="140" ry="52"/>'
    '<ellipse cx="530" cy="76" rx="130" ry="42"/></g>'
    '<g fill="#475569"><ellipse cx="340" cy="58" rx="110" ry="38"/><ellipse cx="480" cy="50" rx="100" ry="36"/></g>'
    '<path d="M428 92 L336 196 L398 196 L366 240 L492 128 L422 128 Z" fill="url(#bolt)" stroke="#fef9c3" stroke-width="4">'
    '<animate attributeName="opacity" values="1;.55;1;.8;1" dur="1.4s" repeatCount="indefinite"/></path>'
    '<path d="M196 108 L150 168 L184 168 L164 206 L238 140 L198 140 Z" fill="#facc15" opacity=".75">'
    '<animate attributeName="opacity" values=".75;.3;.75" dur="2.1s" repeatCount="indefinite"/></path>'
    '<path d="M626 104 L584 158 L614 158 L596 192 L662 132 L626 132 Z" fill="#facc15" opacity=".75">'
    '<animate attributeName="opacity" values=".3;.8;.3" dur="1.7s" repeatCount="indefinite"/></path>',
    grad('sky', [(0, '#0f172a'), (1, '#1e3a5f')]) +
    grad('bolt', [(0, '#fefce8'), (.6, '#facc15'), (1, '#f97316')]))

# ---------------------------------------------------------------- skins
# tema -> (gradiente claras, gradiente escuras, contorno, emblema SVG atras)
EMBLEMS = {
    'aurora': '<path d="M2 14 Q14 2 24 10 T44 6 V0 H2 Z" fill="#34d399" opacity=".8"><animate attributeName="opacity" values=".8;.35;.8" dur="3s" repeatCount="indefinite"/></path>',
    'nebula': '<circle cx="22" cy="22" r="19" fill="none" stroke="#e879f9" stroke-width="2.4" stroke-dasharray="5 4"><animateTransform attributeName="transform" type="rotate" from="0 22 22" to="360 22 22" dur="14s" repeatCount="indefinite"/></circle>',
    'solar': ''.join(f'<path d="M22 22 L{22 + dx} {22 + dy} L{22 + dx2} {22 + dy2} Z" fill="#fbbf24" opacity=".75"/>'
                     for dx, dy, dx2, dy2 in [(-20, -8, -14, -16), (-8, -20, 0, -21),
                                              (8, -20, 15, -15), (20, -6, 20, 4),
                                              (-21, 4, -15, -4)]),
    'ocean': '<path d="M0 34 Q8 27 16 34 T32 34 T48 34 V45 H0 Z" fill="#0284c7" opacity=".75"><animateTransform attributeName="transform" type="translate" values="0 0;-8 0;0 0" dur="2.6s" repeatCount="indefinite"/></path>',
    'ember': '<path d="M22 44 Q6 34 10 18 Q14 26 18 27 Q17 12 26 4 Q28 16 34 21 Q38 14 37 7 Q46 20 39 33 Q33 44 22 44 Z" fill="#f97316" opacity=".8"><animate attributeName="opacity" values=".8;.5;.8" dur="1.8s" repeatCount="indefinite"/></path>',
    'frost': '<g stroke="#7dd3fc" stroke-width="2.6" stroke-linecap="round"><path d="M22 2 V42 M5 12 L39 32 M39 12 L5 32"/></g>',
    'prism': '<path d="M22 3 L41 38 H3 Z" fill="none" stroke="#e879f9" stroke-width="3"><animate attributeName="stroke" values="#e879f9;#38bdf8;#facc15;#e879f9" dur="4s" repeatCount="indefinite"/></path>',
    'void': '<path d="M6 38 Q2 14 22 6 Q42 14 38 38 Q30 26 22 30 Q14 26 6 38 Z" fill="#4c1d95" opacity=".85"/>',
    'bloom': '<g fill="#f472b6"><circle cx="22" cy="8" r="6"/><circle cx="35" cy="17" r="6"/><circle cx="30" cy="32" r="6"/><circle cx="14" cy="32" r="6"/><circle cx="9" cy="17" r="6"/></g><circle cx="22" cy="21" r="5.5" fill="#facc15"/>',
    'storm': '<path d="M27 2 L12 25 H21 L17 43 L34 18 H24 Z" fill="#facc15" opacity=".9"><animate attributeName="opacity" values=".9;.5;.9" dur="1.5s" repeatCount="indefinite"/></path>',
}
SKIN_THEMES = {
    'aurora': (('#ecfdf5', '#34d399', '#0f766e'), ('#134e4a', '#0d9488', '#042f2e'), '#064e3b'),
    'nebula': (('#fdf4ff', '#e879f9', '#86198f'), ('#3b0764', '#a21caf', '#170b2e'), '#581c87'),
    'solar': (('#fffbeb', '#facc15', '#b45309'), ('#78350f', '#d97706', '#451a03'), '#92400e'),
    'ocean': (('#f0f9ff', '#38bdf8', '#075985'), ('#082f49', '#0284c7', '#082f49'), '#0c4a6e'),
    'ember': (('#fff7ed', '#fb923c', '#9a3412'), ('#450a0a', '#ea580c', '#450a0a'), '#7c2d12'),
    'frost': (('#ffffff', '#bae6fd', '#0284c7'), ('#0c4a6e', '#38bdf8', '#082f49'), '#075985'),
    'prism': (('#fdf4ff', '#f0abfc', '#7e22ce'), ('#2e1065', '#c026d3', '#170b2e'), '#6b21a8'),
    'void': (('#ede9fe', '#8b5cf6', '#312e81'), ('#12081f', '#5b21b6', '#000000'), '#2e1065'),
    'bloom': (('#fdf2f8', '#f9a8d4', '#be185d'), ('#500724', '#db2777', '#500724'), '#831843'),
    'storm': (('#fefce8', '#fde047', '#a16207'), ('#1e293b', '#eab308', '#0f172a'), '#713f12'),
}
PIECES = ['wK', 'wQ', 'wR', 'wB', 'wN', 'wP',
          'bK', 'bQ', 'bR', 'bB', 'bN', 'bP']


def skin_piece(theme, piece):
    light, dark, stroke = SKIN_THEMES[theme]
    stops = light if piece.startswith('w') else dark
    src = open(os.path.join(ROOT, 'static', 'pieces', piece + '.svg'),
               encoding='utf-8').read()
    inner = re.sub(r'^<svg[^>]*>', '', src).replace('</svg>', '')
    # preenchimento da peca vira o gradiente do tema; contorno idem
    inner = re.sub(r'fill:\s*#[0-9a-fA-F]{3,6}', 'fill:url(#g)', inner)
    inner = re.sub(r'fill="#[0-9a-fA-F]{3,6}"', 'fill="url(#g)"', inner)
    inner = re.sub(r'stroke:\s*#[0-9a-fA-F]{3,6}', f'stroke:{stroke}', inner)
    inner = re.sub(r'stroke="#[0-9a-fA-F]{3,6}"', f'stroke="{stroke}"', inner)
    grad_def = grad('g', [(0, stops[0]), (.55, stops[1]), (1, stops[2])],
                    x2=0)
    sparkles = ''.join(
        f'<circle cx="{x}" cy="{y}" r="1.7" fill="#fff">'
        f'<animate attributeName="opacity" values="1;.15;1" '
        f'dur="{1.6 + i * .5}s" repeatCount="indefinite"/></circle>'
        for i, (x, y) in enumerate([(7, 9), (38, 7), (40, 34)]))
    return ('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 45 45">'
            f'<defs>{grad_def}</defs>{EMBLEMS[theme]}{inner}{sparkles}'
            '</svg>\n')


def main():
    for name, svg in BANNERS.items():
        path = os.path.join(ROOT, 'static', 'banners', name + '.svg')
        with open(path, 'w', encoding='utf-8') as fh:
            fh.write(svg)
    for theme in SKIN_THEMES:
        folder = os.path.join(ROOT, 'static', 'skins', 'penta_' + theme)
        os.makedirs(folder, exist_ok=True)
        for piece in PIECES:
            with open(os.path.join(folder, piece + '.svg'), 'w',
                      encoding='utf-8') as fh:
                fh.write(skin_piece(theme, piece))
    print('capas:', len(BANNERS), 'skins:', len(SKIN_THEMES), 'x', len(PIECES))


if __name__ == '__main__':
    main()
