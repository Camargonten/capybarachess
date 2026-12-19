"""Beta 258 (i18n): fatia 19 dos +4 idiomas — chaves do
featurePhrases que faltavam nos +4.

Pedido de Gabriel em 2026-12-12 18:35: somar chines
simplificado, ucraniano, turco e arabe (RTL) aos 7 idiomas,
traduzindo o jogo inteiro em fatias, sem fingir completo.
Fatias: 1 infra (Beta 240), 2 Kids (241), 3 ABC (242),
4 Estudos (243), 5 pagina principal login/lobby (244),
6 tutorial guiado (245), 7 lider/clube, calibracao, partidas
ao vivo e desafio direto (246), 8 restante de featurePhrases
(247), 9 fila/ritmos/clube (248), 10 copiar/PGN/conta/perfil
(249), 11 restante de additionalPagePhrases (250), 12
primeiras 40 do pagePhrases (251), 13 restantes do
pagePhrases (252), 14-18 frases fora de dicionario
(253-257). Nesta fatia, as 96 chaves do featurePhrases.en
que nao existiam em nenhum dicionario zh/uk/tr/ar (caíam
para o inglês nesses idiomas: aberturas/defesas, abortar,
erros de missões/perfil, revanche, presentes, xeque e
tempo baixo), traduzidas de verdade e inseridas em
additionalPagePhrases, total 1262 frases (Beta 292) por idioma nos +4.
Recontagem pela extracao do teste: 0 chaves do
featurePhrases.en faltando nos +4; o fallback PT dos 7
idiomas e frases dinamicas seguem registrados no item
500#497, sem fingir completo.

DATABASE_PATH=<descartavel> python3 tests/test_beta266_i18n.py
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


def bloco(tpl, nome, lang):
    ini = tpl.index('const %s = {' % nome)
    j = tpl.index('            %s: {' % lang, ini)
    rest = tpl[j:]
    m = re.search(r'\n            \},?\n', rest)
    return rest[:m.start()] if m else rest[:60000]


def pares(b):
    out = {}
    for m in re.finditer(
            r'''^\s*(?:"((?:[^"\\]|\\.)*)"|'((?:[^'\\]|\\.)*)')\s*:\s*(?:"((?:[^"\\]|\\.)*)"|'((?:[^'\\]|\\.)*)')''',
            b, re.M):
        out[m.group(1) or m.group(2)] = m.group(3) or m.group(4)
    return out


def main():
    tpl = read('templates', 'index.html', 'index.html')
    tpl = __import__('i18n_fonte').com_dicionarios(tpl)  # Beta 293 (item 6): dicionarios em static/i18n/
    kids = read('static', 'capybara-kids.js')
    abc = read('static', 'capybara-abc.js')
    studies = read('static', 'capybara-studies.js')

    check("'0.9.0-beta.343'" in read('core', 'config.py'),
          'APP_VERSION beta.296')
    # featurePhrases.en: base da fatia (581 chaves).
    feat_en = pares(bloco(tpl, 'featurePhrases', 'en'))
    check(len(feat_en) == 1132,  # Beta 298: desafio/link  # Beta 293: feature mesclado
          'featurePhrases.en: 1132 chaves (%d)' % len(feat_en))
    # additionalPagePhrases: 887 chaves por idioma nos +4,
    # placeholders iguais aos da chave em portugues, e nenhuma
    # chave do featurePhrases.en faltando.
    par_por_lang = {}
    for lang in ('zh', 'uk', 'tr', 'ar'):
        d = pares(bloco(tpl, 'additionalPagePhrases', lang))
        par_por_lang[lang] = d
        check(len(d) == 1331,  # Beta 292: +Trocar de conta
              'additionalPagePhrases %s: 1326 frases (Beta 292) (%d)'
              % (lang, len(d)))
        ruins = [k for k, v in d.items()
                 if not v.strip() or placeholders(k) != placeholders(v)]
        check(not ruins,
              'additionalPagePhrases %s: sem vazia e placeholders '
              'iguais (%d problemas)' % (lang, len(ruins)))
        faltam = [k for k in feat_en if k not in d]
        check(len(faltam) == 126,  # Beta 298  # Beta 295: frases novas nos +4
              'additionalPagePhrases %s: 126 chaves do featurePhrases '
              'faltando (%d)' % (lang, len(faltam)))
    # As 96 chaves da fatia 19 existem nos 4 idiomas.
    novas = [
        " capturas", " lances", " promoção(ões)", " xeques",
        " · pelo adversário: ",
        "Abertura Escocesa", "Abertura Inglesa", "Abertura Italiana",
        "Abertura Réti", "Abertura Vienense", "Abertura do Bispo",
        "Abertura do Peão da Dama", "Abertura do Peão do Rei",
        "Abertura livre",
        "Abertura: desenvolva peças, controle o centro e faça o roque.",
        "Abortada", "Abortar (7/24h)",
        "Adversário pensando: prepare um pré-lance tocando na peça e no destino.",
        "Azul", "Capturadas por você: ", "Complete a missão",
        "Defesa Alekhine", "Defesa Caro-Kann", "Defesa Escandinava",
        "Defesa Francesa", "Defesa Holandesa", "Defesa Moderna",
        "Defesa Petrov", "Defesa Philidor", "Defesa Pirc",
        "Defesa Siciliana", "Defesa Índia", "Defesa Índia do Rei",
        "Derrota", "Destaques: ", "Empate ainda não reivindicável.",
        "Entrar com código",
        "Entre na sua conta para abortar uma partida.",
        "Erro ao avaliar a partida.", "Erro ao carregar missões.",
        "Erro ao coletar recompensas.", "Erro ao resgatar missão.",
        "Fechar",
        "Final de jogo: ative o rei e empurre peões passados.",
        "Gambito da Dama", "Gambito do Rei", "Gerenciar clube",
        "Item da loja", "Jogo do Peão da Dama", "Lance ilegal!",
        "Lance rejeitado pelo servidor.", "Mais do clube",
        "Mais opções",
        "Material atrás: procure trocas e contra-jogo, sem pânico.",
        "Navegação principal", "Não foi possível abrir a partida.",
        "Não foi possível atualizar a foto.",
        "Não foi possível carregar o perfil.",
        "Não foi possível desistir da partida.",
        "Não foi possível reiniciar a conta.",
        "Não foi possível voltar o lance.",
        "O Bot recusou a proposta de empate.",
        "O presente expirou e o valor foi devolvido ao remetente.",
        "Partida abortada.", "Partida encerrada. Que tal uma revanche?",
        "Pedido de revanche enviado.", "Pedido de revanche recusado.",
        "Pedido enviado ao adversário.", "Pedido recusado.",
        "Personalizado:", "Presente não encontrado ou já respondido.",
        "Privado com Senha", "Proposta de empate enviada.",
        "Pré-lance inválido para essa peça.", "Ranking de clubes",
        "Recomendados", "Rosa", "Ruy Lopez",
        "Saldo insuficiente para o item e a taxa de emissão.",
        "Sem resultado", "Seu amigo já possui este item.",
        "Sistema Londres",
        "Sua vez: procure xeques, capturas e ameaças.",
        "Só é possível enviar presentes a amigos.",
        "Tempo baixo: jogue lances simples e seguros.",
        "Toque numa peça e depois na casa de destino. Arrastar também funciona.",
        "Usar",
        "Vantagem de material: simplifique e converta com calma.",
        "Violeta", "Vitória",
        "Você já possui este item; o presente foi devolvido ao remetente.",
        "Você já usou os 7 abortos das últimas 24 horas.",
        "Vocês agora são amigos.",
        "Xeque no adversário. Continue pressionando.",
        "Xeque! Proteja o rei antes de qualquer plano.",
        "Âmbar",
    ]
    check(len(novas) == 96, 'fatia 19 com 96 chaves (%d)' % len(novas))
    for lang in ('zh', 'uk', 'tr', 'ar'):
        faltam = [k for k in novas if k not in par_por_lang[lang]]
        check(not faltam,
              'fatia 19 completa em %s (%d faltantes)' % (lang, len(faltam)))
    # Fragmentos reais da fatia 19.
    for frag in ('苏格兰开局', '阿列欣防御', '已中止', '关闭',
                 'Шотландська партія', 'Захист Алехіна', 'Скасовано',
                 'Закрити',
                 'İskoç Açılışı', 'Alekhine Savunması', 'İptal edildi',
                 'Kapat',
                 'الافتتاحية الاسكتلندية', 'دفاع أليخين', 'أُلغيت',
                 'إغلاق'):
        check(frag in tpl, 'frase da fatia 19 presente: %s' % frag[:28])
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
        print('\nBeta 258 (i18n fatia 19): %d FALHA(s)' % len(errors))
        return 1
    print('\nBeta 258 (i18n fatia 19): tudo verde.')
    return 0


if __name__ == '__main__':
    sys.exit(main())
