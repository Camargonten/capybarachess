#!/usr/bin/env python3
"""Beta 355: fila do Gabriel (coordenadas, pos-partida, painel).

Item 1: numeros das fileiras do lado DIREITO em Estudos/ABC.
Item 2: pos-partida no celular sem corte (resize vale encerrado)
        e sem sobreposicao (orcamento de altura da folha).
Uso: python3 tests/test_beta355_fila.py
"""
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def read(rel):
    return (ROOT / rel).read_text(encoding='utf-8', errors='ignore')


def main():
    index = read('templates/index.html/index.html')
    css = read('static/capybara-beta.css')
    abc = read('static/capybara-abc.js')
    learning = read('static/capybara-learning.css')
    imr_js = read('static/js/immersao.js')
    imr_css = read('static/css/immersao.css')

    # Item 1: treino Coordenadas, numero na ultima coluna visual.
    assert 'f === 7 ? `<span class="coord-label coord-rank' in index
    assert "f === 0 ? `<span" not in index
    # ABC: numero na coluna h, CSS a direita, ponto nao apaga numero.
    assert "if (f === 7) content += '<span class=\"abc-rank\"" in abc
    assert "content += '<span class=\"abc-dot\"" in abc
    assert ".abc-rank { position: absolute; right: 3px;" in learning
    # Meu xadrez: idem.
    assert "if (f === 7) {" in imr_js and ".imr-coord.rank{right:2px" in imr_css
    # Estudos/gambitos (chessboard.js): numero deslocado p/ direita.
    assert "#study-board .numeric-fc462, #gambit-board .numeric-fc462" in css
    assert "left: calc(800% - 13px) !important;" in css
    assert "z-index: var(--z-local);" in css
    assert "#coords-board { direction: ltr; }" in css

    # Item 2: resize nao desiste mais com a partida encerrada.
    assert "if (!board || !matchActive || boardDragActive) return;" not in index
    assert "if (!matchActive && !document.body.classList.contains('beta-game-over')) return;" in index
    assert index.count("scheduleBoardResize(); });") >= 2  # fim + espectador
    # Orcamento da folha e tabuleiro sem piso que estoura.
    assert "--sheet-h: min(30dvh, 208px)" in css
    assert "calc(100dvh - var(--sheet-h) - 208px - env(safe-area-inset-bottom, 0px))" in css
    assert "body.beta-game-over #capybara-guide { display: none !important; }" in css
    assert "body.beta-game-over #bot-speech.hidden { display: none !important; }" in css
    # Contas do orcamento (chrome ~184px + folha + tabuleiro <= tela).
    for w, h in [(360, 640), (390, 844), (320, 568)]:
        sheet = min(0.30 * h, 208)
        board = min(w - 16, max(192, h - sheet - 208))
        assert board + 184 + sheet + 8 <= h + 1, (w, h, board, sheet)

    # Volta 4 do juiz 1: rotulo do treino com CSS real (nada de
    # classe arbitraria que o Tailwind estatico nao tem), letras
    # do chessboard.js com contraste e status limpo na rodada.
    assert 'coord-label coord-rank' in index and 'coord-clara' in index
    assert 'text-[#ffffff]' not in index and 'text-[#4a2c14]' not in index
    assert '#coords-board .coord-clara { color: #4a2c14; }' in css
    assert '.white-1e1d7 .alpha-d2270' in css and '.black-3c85d .alpha-d2270' in css
    assert index.count("getElementById('coords-status').textContent = '';") >= 2

    # Renumeracao.
    assert "APP_VERSION = '0.9.0-beta.357'" in read('core/config.py')
    assert "?v=beta354" not in index and "?v=beta357" in index
    assert "capybara-beta-shell-v357" in read('static/sw.js')
    print('test_beta355_fila: ok')


if __name__ == '__main__':
    main()
