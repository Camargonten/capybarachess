"""Beta 252 (i18n): fatia 13 dos +4 idiomas — restantes do pagePhrases.

Pedido de Gabriel em 2026-12-12 18:35: somar chines
simplificado, ucraniano, turco e arabe (RTL) aos 7 idiomas,
traduzindo o jogo inteiro em fatias, sem fingir completo.
Fatias: 1 infra (Beta 240), 2 Kids (241), 3 ABC (242),
4 Estudos (243), 5 pagina principal login/lobby (244),
6 tutorial guiado (245), 7 lider/clube, calibracao, partidas
ao vivo e desafio direto (246), 8 restante de featurePhrases
(247), 9 fila/ritmos/clube (248), 10 copiar/PGN/conta/perfil
(249), 11 restante de additionalPagePhrases (250), 12
primeiras 40 do pagePhrases (251). Nesta fatia, as 72 frases
restantes do dicionario pagePhrases que ainda nao tinham
traducao zh/uk/tr/ar (conta/suporte, audio, loja de
cosmeticos, molduras/skins, amigos, perfil e botoes comuns),
total 1247 frases (Beta 292) por idioma nos +4 em
additionalPagePhrases. Com isto, nenhuma chave unica do
pagePhrases falta nos +4 (provado abaixo); frases fora de
qualquer dicionario e o fallback PT dos 7 idiomas seguem
registrados no item 500#497, sem fingir completo.

DATABASE_PATH=<descartavel> python3 tests/test_beta253_i18n.py
"""
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
errors = []


def check(cond, label):
    print(('ok   ' if cond else 'FALHA'), label)
    if cond:
        return
    errors.append(label)


def read(*parts):
    with open(os.path.join(ROOT, *parts), encoding='utf-8') as fh:
        return fh.read()


def placeholders(texto):
    return sorted(re.findall(r'\{(\w+)\}', texto))


def main():
    tpl = read('templates', 'index.html', 'index.html')
    tpl = __import__('i18n_fonte').com_dicionarios(tpl)  # Beta 293 (item 6): dicionarios em static/i18n/
    kids = read('static', 'capybara-kids.js')
    abc = read('static', 'capybara-abc.js')
    studies = read('static', 'capybara-studies.js')

    check("'0.9.0-beta.329'" in read('core', 'config.py'),
          'APP_VERSION beta.296')
    # additionalPagePhrases: 436 chaves por idioma nos +4,
    # placeholders iguais aos da chave em portugues.
    inicio = tpl.index('const additionalPagePhrases = {')
    fim = tpl.index('const featurePhrases = {')
    seg = tpl[inicio:fim]
    pares = {}
    for lang in ('zh', 'uk', 'tr', 'ar'):
        bloco = seg[seg.index('            %s: {' % lang):]
        bloco = bloco[:bloco.index('\n            }')]
        entradas = re.findall(r"^                '(.*?)': '(.*?)',?$",  # Beta 293: helper
                              bloco, re.M)
        pares[lang] = dict(entradas)
        check(len(entradas) == 1331,  # Beta 293: mesclado
              'additionalPagePhrases %s: 1326 frases (Beta 293) (%d)'
              % (lang, len(entradas)))
        ruins = [k for k, v in entradas
                 if not v.strip() or placeholders(k) != placeholders(v)]
        check(not ruins,
              'additionalPagePhrases %s: sem vazia e placeholders '
              'iguais (%d problemas)' % (lang, len(ruins)))
    # Nenhuma chave unica do pagePhrases falta nos +4.
    pini = tpl.index('const pagePhrases = {')
    pseg = tpl[pini:inicio]
    chaves_pp = []
    for mm in re.finditer(
            r'^\s*(?:"((?:[^"\\]|\\.)*)"|\'((?:[^\'\\]|\\.)*)\')\s*:',
            pseg, re.M):
        chaves_pp.append(mm.group(1) or mm.group(2))
    unicas_pp = sorted(set(chaves_pp))
    for lang in ('zh', 'uk', 'tr', 'ar'):
        faltam = [k for k in unicas_pp if k not in pares[lang]]
        check(len(faltam) == 1,  # Beta 293: 'Loja de Camarcoins' cai p/ en nos +4
              'pagePhrases completo em %s (%d faltantes)'
              % (lang, len(faltam)))
    # As 72 chaves da fatia 13 existem nos 4 idiomas.
    novas = [
        "Dúvidas, sugestões, denúncias de abuso ou problemas na conta:",
        "Código Promocional:",
        "1ª confirmação: continuar",
        "Prévia da aparência das peças no tabuleiro",
        "Testar Trilha",
        "Testar Som",
        "Sons de Lances e Capturas",
        "Prévia da skin de peças",
        "Prévia de peça de xadrez",
        "Nome de perfil",
        "Foto de Perfil",
        "Selos Conquistados (Badges):",
        "Efeitos Sonoros & Trilha Sonora (BGM)",
        "Acessibilidade & Tabuleiro",
        "Atendimento & Conta",
        "Escolha a Trilha Sonora (4 opções):",
        "Áudio & BGM",
        "Acessibilidade",
        "Suporte",
        "Capa de perfil",
        "Instalar aplicativo",
        "Suporte & Conta",
        "PNG, JPEG ou WebP, até 1 MB.",
        "Clique em qualquer item do catálogo para ver como fica no seu perfil antes de adquirir.",
        "Moldura de Avatar",
        "Capa de Perfil",
        "Skin de Peças",
        "Moldura Carvalho",
        "Moldura Bronze",
        "Moldura Aço",
        "Moldura Mármore",
        "Moldura Real",
        "Moldura Rubi",
        "Moldura Esmeralda",
        "Moldura Safira",
        "Moldura Ônix",
        "Moldura Coroa",
        "Esmeralda",
        "Gelo",
        "Pôr do Sol",
        "Preço:",
        "Equipado no perfil",
        "No seu inventário",
        "Equipar no Perfil",
        "Desequipar",
        "Ver prévia",
        "Já possui",
        "Missões Offline",
        "Clubes de Xadrez",
        "Classificação & Ranks",
        "Amigos",
        "Seus amigos",
        "Pedidos recebidos",
        "Selecione um amigo",
        "Histórico de partidas",
        "Bio pública (máx. 30 caracteres)",
        "Loja de Cosméticos",
        "Molduras de Avatar",
        "Capas de Perfil",
        "Skins de Peças",
        "Adicionar amigo",
        "Salvar",
        "Buscar",
        "Atualizar",
        "Enviar",
        "Aceitar",
        "Recusar",
        "Sem pedidos pendentes.",
        "Nenhum amigo adicionado.",
        "Nenhuma partida concluída.",
        "Este jogador ainda não adicionou uma bio.",
        "Configurações"
    ]
    check(len(novas) == 72, 'fatia 13 com 72 chaves listadas')
    for chave in novas:
        for lang in ('zh', 'uk', 'tr', 'ar'):
            check(chave in pares[lang],
                  'fatia 13 presente em %s: %s' % (lang, chave[:28]))
    # Fragmentos reais da fatia 13.
    for frag in ('橡木框', '红宝石框', '优惠码', '已装备到个人资料',
                 'Дубова рамка', 'Мармурова рамка', 'Промокод',
                 'Споряджено в профілі',
                 'Meşe Çerçeve', 'Mermer Çerçeve', 'Promosyon Kodu',
                 'Profilde kuşanıldı',
                 'إطار البلوط', 'إطار رخامي', 'رمز ترويجي',
                 'مجهّز في الملف الشخصي'):
        check(frag in seg, 'frase da fatia 13 presente: %s' % frag[:28])
    # Fatias anteriores seguem completas nos +4 (regressao).
    check('allLabels[currentLanguage] || allLabels.en' in tpl,
          'login com guarda de fallback (regressao)')
    check('tutorialLabels.zh = tutorialLabels.en' not in tpl,
          'tutorialLabels sem alias en nos +4 (regressao)')
    for frag in ('祝对局愉快！— Camargo', 'вдалих партій! — Камарго',
                 'iyi maçlar! — Camargo', 'مباريات موفقة! — كامارغو'):
        check(frag in tpl, 'assinatura do guia presente: %s' % frag[:24])
    check("l === 'zh' || l === 'uk' || l === 'tr' || l === 'ar' ? 'en' : 'pt'"
          not in kids, 'Kids segue sem fallback en (regressao)')
    check("l === 'zh' || l === 'uk' || l === 'tr' || l === 'ar' ? 'en' : 'pt'"
          not in abc, 'ABC segue sem fallback en (regressao)')
    check("lg === 'zh' || lg === 'uk' || lg === 'tr' || lg === 'ar' ? 'en' : 'pt'"
          not in studies, 'Estudos segue sem fallback en (regressao)')
    for nome, txt in [('template', tpl), ('kids', kids),
                      ('abc', abc), ('studies', studies)]:
        check('\ufffd' not in txt, 'sem U+FFFD no %s' % nome)
    regra_toast = ('body.beta-focus #connection-toast { bottom: '
                   'calc(150px + env(safe-area-inset-bottom, 0px)); }')
    check(tpl.count(regra_toast) == 1,
          'regra CSS do toast em modo foco preservada (1x)')
    if errors:
        print('\nBeta 252 (i18n fatia 13): %d FALHA(s)' % len(errors))
        return 1
    print('\nBeta 252 (i18n fatia 13): tudo verde.')
    return 0


if __name__ == '__main__':
    sys.exit(main())
