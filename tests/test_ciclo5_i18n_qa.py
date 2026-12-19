"""Ciclo 5 (i18n/QA): frases dos blocos que ficavam em PT + frases novas.

Prints ciclo5 (zh/ar) mostraram em PT: painel Esqueci minha senha,
interior do clube, titulo Notificacoes, Bullet/Blitz/Rapidas da
Bermuda e a frase da tela Jogar atras do tutorial; o adversarial
achou o toast de saida da fila sem localizeStaticPhrase. Conferencia
nos dicionarios: essas 15 frases JA estavam traduzidas nos 10
idiomas -- o vazamento e de varredura (translateStaticPage pula
subarvore .hidden e ninguem re-traduz ao abrir o painel; toast sem
localizeStaticPhrase no template). Este teste trava a metade
dicionario: as 15 presentes e nao vazias nos 10 idiomas, para a
correcao do front (re-traduzir ao abrir) nao depender de frase
faltante. A metade template esta documentada em
reports/ciclo5-impl-i18n-qa.md (fora do territorio i18n/QA).

Frases novas do ciclo 5, na additional dos 10 idiomas (secao que
localizeStaticPhrase/translateFeaturePhrase leem em todos):
- 'Mostrar mais membros': rotulo estatico inicial do clube, faltava
  nos 10 (a versao dinamica com {shown}/{total} ja existia);
- presente premium com a moeda certa (adversarial 7);
- confirmacao de entrar na fila desistindo da partida (adv. 5)
  + botao 'Desistir e entrar na fila', na redacao exata do front;
- confirmacao de gerar codigo novo invalidando o anterior (adv. 6)
  + botao 'Gerar novo codigo', idem;
- 'ou' do preco duplo da colecao brasileira (prints P1-5), na
  forma que o front implementou (localizeStaticPhrase('ou'));
- mensagem 409 do servidor (fila com PvP ativo, adv. 5).

Sem servidor: le static/i18n/*.js.
"""
import json
import pathlib
import re
import unittest

ROOT = pathlib.Path(__file__).resolve().parent.parent
LANGS = ["en", "es", "fr", "ru", "de", "hi", "zh", "uk", "tr", "ar"]


def carregar(lang):
    texto = (ROOT / "static" / "i18n" / (lang + ".js")).read_text(
        encoding="utf-8")
    return json.loads(texto.split("window.__capybaraI18n." + lang + "=", 1)[1]
                      .rstrip().rstrip(";"))


DICTS = {lang: carregar(lang) for lang in LANGS}
UNIAO = {lang: set().union(*[set(s) for s in DICTS[lang].values()])
         for lang in LANGS}

# Blocos em PT nos prints zh/ar + toast da fila (adversarial 9):
# ja traduzidas nos 10; o defeito e nao re-traduzir ao abrir.
BLOCOS_15 = [
    "Use seu código de recuperação (gerado em Configurações). "
    "Vinculou o Google? Entre com ele pelo botão acima. Sem código "
    "e sem Google, não há como recuperar.",
    "Nome de usuário único",
    "Redefinir senha",
    "Sair do Clube",
    "Mais do clube",
    "Gerenciar clube",
    "Desafios no Clube",
    "+ Criar Desafio",
    "Chat do Clube",
    "Notificações",
    "Bullet",
    "Blitz",
    "Rápidas",
    "Online as cores são sorteadas automaticamente. Ninguém escolhe.",
    "Você saiu da fila ranqueada.",
]

NOVAS_8 = [
    "Mostrar mais membros",
    "Enviar {item} para {recipient} por {total} Pentacoin?",
    "Entrar na fila desiste da sua partida atual. Continuar?",
    "Desistir e entrar na fila",
    "Gerar um código novo invalida o código anterior. Continuar?",
    "Gerar novo código",
    "ou",
    "Você tem uma partida ativa. Entrar na fila desiste dela.",
]


def placeholders(texto):
    return sorted(re.findall(r"\{(\w+)\}", texto))


class Ciclo5I18nQaTest(unittest.TestCase):
    def test_15_blocos_ocultos_traduzidos_nos_10(self):
        self.assertEqual(len(BLOCOS_15), 15)
        for lang in LANGS:
            for frase in BLOCOS_15:
                self.assertIn(frase, UNIAO[lang], (lang, frase))
                valor = next(DICTS[lang][s][frase] for s in DICTS[lang]
                             if frase in DICTS[lang][s])
                self.assertTrue(valor.strip(), (lang, frase))
                self.assertNotIn("\ufffd", valor, (lang, frase))

    def test_8_frases_novas_na_additional_dos_10(self):
        self.assertEqual(len(NOVAS_8), 8)
        for lang in LANGS:
            for frase in NOVAS_8:
                self.assertIn(frase, DICTS[lang]["additional"],
                              (lang, frase))
                valor = DICTS[lang]["additional"][frase]
                self.assertTrue(valor.strip(), (lang, frase))
                self.assertEqual(placeholders(valor), placeholders(frase),
                                 (lang, frase))
                self.assertNotIn("\ufffd", valor, (lang, frase))

    def test_presente_pentacoin_espelha_o_camarcoins(self):
        # Mesma frase do presente comum, so a moeda muda (adv. 7):
        # placeholders iguais e 'Pentacoin' presente nos 10.
        frase = "Enviar {item} para {recipient} por {total} Pentacoin?"
        for lang in LANGS:
            valor = DICTS[lang]["additional"][frase]
            self.assertIn("Pentacoin", valor, lang)
            self.assertNotIn("Camarcoins", valor, lang)
        self.assertEqual(
            DICTS["en"]["additional"][frase],
            "Send {item} to {recipient} for {total} Pentacoin?")
        self.assertEqual(
            DICTS["zh"]["additional"]["Mostrar mais membros"],
            "显示更多成员")
        self.assertEqual(DICTS["ar"]["additional"]["ou"], "أو")
        self.assertEqual(DICTS["en"]["additional"]["ou"], "or")


if __name__ == "__main__":
    unittest.main()
