# Beta 285 (500#416): assinatura dos assets SVG originais do Capybara Chess.
#
# Decisao registrada no item 416: os assets ORIGINAIS (avatares, banners e
# o icone do app) ganham assinatura discreta em <metadata> (criador/direitos)
# mais um comentario no topo do arquivo. Nada visivel muda na tela: avatar
# aparece pequeno no perfil e uma marca d'agua legivel ali seria ruido que
# polui a interface; a assinatura embutida cumpre o papel honesto descrito
# na SEGURANCA.md ("marca d'agua/assinatura discreta nos assets originais")
# sem prejudicar a experiencia. Quem copiar o arquivo carrega junto a
# prova de origem do Capybara Chess.
#
# Pecas (static/pieces) e skins (static/skins) NAO sao assets originais:
# derivam do conjunto padrao de Colin M. L. Burnett (cburnett), mantem a
# licenca original (ver NOTICE.md) e nao devem carregar assinatura de
# autoria do Capybara. Este script reprova se elas aparecerem assinadas.
#
# Uso:
#   python scripts/check_asset_signatures.py          -> so confere (CI)
#   python scripts/check_asset_signatures.py --write  -> assina quem falta
# Asset original novo (avatar/banner novo) entra pelo --write e o gate do
# CI passa a exige-lo nas proximas rodadas.

import glob
import os
import re
import sys
import xml.etree.ElementTree as ET

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

# Bloco inserido logo apos a tag de abertura <svg ...>. O namespace dc e
# declarado no proprio <metadata> para o arquivo continuar XML valido sem
# tocar nos atributos da raiz (nada de renderizacao muda).
ASSINATURA = (
    '<metadata xmlns:dc="http://purl.org/dc/elements/1.1/">'
    '<dc:creator>Capybara Chess</dc:creator>'
    '<dc:rights>Capybara Chess - asset original do jogo</dc:rights>'
    '</metadata>'
)
COMENTARIO = '<!-- Capybara Chess: asset original assinado (ver NOTICE.md). -->\n'
MARCADOR = '<dc:creator>Capybara Chess</dc:creator>'
ABERTURA_SVG = re.compile(r'<svg\b[^>]*>')


def assets_originais():
    """Arquivos SVG criados pelo projeto (a assinar)."""
    caminhos = sorted(
        glob.glob(os.path.join(RAIZ, 'static', 'avatars', '*.svg'))
        + glob.glob(os.path.join(RAIZ, 'static', 'banners', '*.svg'))
        + [os.path.join(RAIZ, 'static', 'capybara-icon.svg')]
    )
    return [c for c in caminhos if os.path.exists(c)]


def assets_terceiros():
    """SVG derivados de terceiros (cburnett): nunca assinados como nossos."""
    return sorted(
        glob.glob(os.path.join(RAIZ, 'static', 'pieces', '*.svg'))
        + glob.glob(os.path.join(RAIZ, 'static', 'skins', '**', '*.svg'),
                    recursive=True)
    )


def ler(caminho):
    with open(caminho, encoding='utf-8') as fh:
        return fh.read()


def assinar(texto):
    """Insere comentario + <metadata> num SVG; devolve (texto, mudou)."""
    if MARCADOR in texto:
        return texto, False
    # A assinatura entra depois da tag de abertura; se nao houver <svg>,
    # o arquivo nao e um SVG valido e o --write se recusa a mexer.
    m = ABERTURA_SVG.search(texto)
    if not m:
        raise ValueError('tag <svg> nao encontrada')
    novo = texto[:m.end()] + ASSINATURA + texto[m.end():]
    if not novo.startswith('<!--'):
        novo = COMENTARIO + novo
    return novo, True


def conferir():
    """Devolve a lista de problemas (vazia = tudo certo)."""
    problemas = []
    for caminho in assets_originais():
        texto = ler(caminho)
        rel = os.path.relpath(caminho, RAIZ)
        if MARCADOR not in texto:
            problemas.append(f'{rel}: asset original SEM assinatura')
        try:
            ET.parse(caminho)
        except ET.ParseError as exc:
            problemas.append(f'{rel}: XML invalido apos assinatura ({exc})')
    for caminho in assets_terceiros():
        if MARCADOR in ler(caminho):
            rel = os.path.relpath(caminho, RAIZ)
            problemas.append(
                f'{rel}: asset de terceiro (cburnett) com assinatura '
                'de autoria do Capybara — nao pode')
    return problemas


def main():
    escrever = '--write' in sys.argv[1:]
    if escrever:
        # Modo manutencao: assina os originais que ainda nao tem assinatura
        # e revalida o XML de cada um antes de gravar (arquivo quebrado
        # pelo processo nao e salvo).
        for caminho in assets_originais():
            texto = ler(caminho)
            novo, mudou = assinar(texto)
            if mudou:
                ET.fromstring(novo)
                with open(caminho, 'w', encoding='utf-8') as fh:
                    fh.write(novo)
                print(f'assinado: {os.path.relpath(caminho, RAIZ)}')
    problemas = conferir()
    if problemas:
        print('check_asset_signatures: FALHOU')
        for p in problemas:
            print(f'  - {p}')
        return 1
    print(f'check_asset_signatures: OK '
          f'({len(assets_originais())} originais assinados, '
          f'{len(assets_terceiros())} de terceiros sem assinatura)')
    return 0


if __name__ == '__main__':
    sys.exit(main())
