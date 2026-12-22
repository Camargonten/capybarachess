"""Ciclo 4 (i18n): trava o que o gate i18n_coverage_test.js nao enxerga.

O gate so cobre literais de localizeStaticPhrase/translateFeaturePhrase
no template (353 x 10) e, para ru/de/hi, aceita o ingles do pagePhrases.
Texto estatico (walker), mensagem do servidor, nome de item da loja e
traducao morta na secao page ficavam fora. Este teste trava:
- igualdade da uniao de chaves entre os 10 idiomas (1603 apos o
  ciclo 7: +1 frase multi-aba; ciclo 6: +4 na additional) e contagens
  exatas por secao;
- as 122 frases zh/uk/tr/ar na secao additional (onde applyI18nData
  carrega; page de zh/uk/tr/ar e ignorada em runtime);
- as 7 frases Kids/ABC/Elo: fr na page, ru/de/hi na additional;
- as 3 traducoes ru/de/hi movidas da page (morta) para a additional;
- as 8 mensagens do servidor que chegam ao jogador, nos 10 idiomas,
  incl. o modelo 'Escolha ate {n} itens.' (os literais 3/4 ja existiam;
  o padrao em serverMessagePatterns entrou no template na passada
  final e e provado em runtime por test_beta289_final_a, teto 7);
- os 12 nomes da colecao brasileira nos 10 idiomas (additional);
- as 2 frases novas do front do ciclo 4 ('Mostrar mais jogadores' e
  o aria-label 'Item do presente') na additional dos 10 idiomas;
- as 34 mensagens so do painel FORA do dicionario do jogo (decisao do
  relatorio ciclo4-i18n secao 4.2: nao inchar o front do jogador);
- placeholders {..} de todas as entradas iguais aos da frase PT.
Sem servidor: le static/i18n/*.js.
"""
import json
import pathlib
import re
import unittest

ROOT = pathlib.Path(__file__).resolve().parent.parent
LANGS = ["en", "es", "fr", "ru", "de", "hi", "zh", "uk", "tr", "ar"]
PLUS4 = ["zh", "uk", "tr", "ar"]


def carregar(lang):
    texto = (ROOT / "static" / "i18n" / (lang + ".js")).read_text(encoding="utf-8")
    return json.loads(texto.split("window.__capybaraI18n." + lang + "=", 1)[1]
                      .rstrip().rstrip(";"))


DICTS = {lang: carregar(lang) for lang in LANGS}
UNIAO = {lang: set().union(*[set(s) for s in DICTS[lang].values()]) for lang in LANGS}

FRASES_122 = ['+ Criar Desafio', '-- moedas', '-100 Elo até +200 Elo', '1 de 13', '10 gambitos · lição com o Camargo · 50 exercícios de cada', 'A bandeira é definida automaticamente pela região da conta Google e não pode ser alterada.', 'A senha deve ter de 7 a 128 caracteres e incluir pelo menos um símbolo.', 'ABC do Xadrez', 'Abrir presente', 'Acerte a casa no tabuleiro, de brancas e de pretas', 'Adversários oficiais:', 'Aguardando resposta do adversário', 'Ameaças', 'Animações', 'Apaga a conta e os seus dados pessoais para sempre. Não pode ser desfeito.', 'Apaga moedas, rating, itens, selos e mensagens mantendo apenas seu nick e senha.', 'Avaliar partida (precisão + barrinha)', 'Bandeira do perfil', 'Barrinha', 'Bio', 'Bispo', 'Botão direito: cancelar', 'Brilho do tabuleiro', 'Cancelar Desafio', 'Carregando Capybara Chess…', 'Carregando jogadores online...', 'Cavalo', 'Chat da partida', 'Chat do Clube', 'Como excluir', 'Compartilhar resumo', 'Conclua duas partidas de calibração antes de acessar o modo clássico.', 'Conclua duas partidas de calibração antes de buscar bots clássicos.', 'Conclua duas partidas de calibração antes do modo ranqueado.', 'Conclua sua partida atual antes de entrar na fila ranqueada.', 'Confirmar cada lance antes de enviar', 'Convite para partida', 'Coordenadas', 'Curso para iniciantes: peças, xeque e mate, jogando', 'Desafiar para partida', 'Desafio Online Direto', 'Desafios no Clube', 'Desbloqueada', 'Detectar bandeira', 'Dica', 'Menu', 'Durante a calibração, escolha um dos cinco bots oficiais iniciais.', 'Enviar presente', 'Escolher bot', 'Estatísticas', 'Estudos de gambitos', 'Excluir minha conta', 'Exercícios', 'Exibir Selo Oficial de Mestre no Nick', 'Falar com o Suporte Oficial:', 'Faça seu primeiro lance', 'Filtro de Elo', 'Foco', 'Fundar novo clube (custo: 600 Camarcoins)', 'Imagem inválida ou muito grande (máximo 1MB em base64).', 'Incrível!', 'Loja de Camarcoins', 'Membros do Clube', 'Mensagem opcional (até 200 caracteres)', 'Modo Kids', 'Modo foco', 'Modo foco (tecla F)', 'Mostrar peças ameaçadas (tecla T)', 'Mostrar senha', 'Mostrar solução', 'Nenhuma recompensa disponível para coletar.', 'Nome do Clube', 'Não foi possível validar o login do Google.', 'O Google não confirmou um e-mail válido para esta conta.', 'O adversário pediu para voltar o lance dele. Aceitar?', 'O adversário propôs empate. Aceitar?', 'Online as cores são sorteadas automaticamente. Ninguém escolhe.', 'PGN da partida', 'Para crianças de 4 a 10 anos: peças-personagem e doces para pegar', 'Pedidos para entrar no clube', 'Privacidade:', 'Prévia', 'Prévia da capa selecionada', 'Prévia das peças no tabuleiro', 'Próxima partida', 'Próximo problema', 'Qualquer foto do aparelho; ela é reduzida automaticamente.', 'Classificação', 'Recarregar', 'Reiniciar Conta do Zero', 'Reivindicar Empate', 'Reivindicar vitória', 'Repetir agora', 'Revanche aceita.', 'Revisar partida', 'Sair do Clube', 'Sair do foco', 'Selecione um item', 'Selos de Bots', 'Senha de Entrada:', 'Seta', 'Seu tempo acabou. Você perdeu a partida.', 'Termos de uso', 'Tipo da partida do link:', 'Torre', 'Um presente chegou!', 'Vibração', 'Você já possui este item.', 'XEQUE-MATE!', 'Ícone', '← Gambitos', '← Menu', '↩ Posição', '☰ Menu', '♟ Estudos de gambitos', '♟ Posição inicial', '✓ Aceitar', '✓ Aceitar empate', '✓ Confirmar', '✕ Sair da análise', '✗ Cancelar', '✗ Recusar']
FRASES_7 = ['ABC do Xadrez', 'Acerte a casa no tabuleiro, de brancas e de pretas', 'Adversários oficiais:', 'Curso para iniciantes: peças, xeque e mate, jogando', 'Filtro de Elo', 'Modo Kids', 'Para crianças de 4 a 10 anos: peças-personagem e doces para pegar']
MORTAS_3 = ['Conversar', 'Jogadores', 'Não foi possível sair. Verifique a conexão e tente de novo.']
SERVIDOR_8 = ['A nova senha deve ser diferente do código de recuperação.', 'Escolha ate {n} itens.', 'Título do relatório deve ter entre 3 e 120 caracteres.', 'Descrição deve ter entre 5 e 2000 caracteres.', 'Presente não encontrado.', 'Este presente já foi resgatado ou encerrado.', 'Este presente expirou.', 'Presente já resgatado.'] + ['Campos do relatório devem ser texto.', 'Código de recuperação indisponível para esta conta.', 'Presente inválido. Fale com a administração.', 'Você já tem este item.', 'Saldo no limite máximo permitido. O presente continua pendente; fale com a administração.', 'Inventário inválido. Fale com a administração.']  # mescla 344: +6 do jogador
COLECAO_12 = ['Moldura Rio da Capivara', 'Capa Rio da Capivara', 'Peças Rio da Capivara', 'Moldura Pantanal', 'Capa Pantanal', 'Peças Pantanal', 'Moldura Café & Madeira', 'Capa Café & Madeira', 'Peças Café & Madeira', 'Moldura Carnaval', 'Capa Carnaval', 'Peças Carnaval']
PAINEL_34 = ['ADMIN_API_SECRET não configurado no servidor do jogo.', 'Acesso restrito a administradores.', 'Acima de {n} Pentacoins exige aprovação do Dono.', 'Apenas presentes expirados podem ser reenviados.', 'Banimento permanente exige cargo Dono.', 'Cargo "{role}" não tem permissão para esta ação.', 'Cargo Suporte não tem permissão para reenviar este presente.', 'Cargo administrativo inválido.', 'Confirmação inválida: digite o nick exato do jogador.', 'Conta administrativa não pode ser banida.', 'Conta sem 2FA. Peça ao Dono para salvá-la de novo.', 'Credencial da API administrativa inválida.', 'Credencial interna inválida.', 'Código 2FA (TOTP) inválido.', 'Informe usuário (>=3), cargo válido e senha (>=8 caracteres).', 'Informe usuário e senha.', 'Item não encontrado no catálogo.', 'Item raro (Pentacoin) exige aprovação do Dono.', 'Limite diário de {n} Camarcoins atingido.', 'Motivo do banimento é obrigatório.', 'Operador desativado.', 'Operador não encontrado ou desativado.', 'Operador ou senha inválidos.', 'Presente acima de {n} Camarcoins exige aprovação do Dono.', 'Presente não está mais pendente.', 'Quantidade inválida (1 a 1.000.000).', 'Quantidade inválida (1 a 100.000).', 'Reenvio deste presente exige aprovação do Dono.', 'Relatório não encontrado.', 'Status inválido.', 'Suporte não pode enviar Pentacoins.', 'Suporte não pode enviar itens de catálogo.', 'Suporte só pode enviar até {n} Camarcoins.', 'Tipo de presente inválido.'] + ['A mensagem parece conter senha/token. ', 'Banimento permanente só o Dono altera.', 'Banimento permanente é só do Dono.', 'Cancelar este presente exige aprovação do Dono.', 'Cargo administrativo inválido. Entre de novo.', 'Chave de idempotência já usada com ', 'Chave de idempotência obrigatória.', 'Conta de funcionário da equipe só o Dono pode banir.', 'Conta do Dono não pode ser banida.', 'Duração de banimento inválida.', 'Esse nome é o do Dono.', 'Esse nome é o do Dono. Escolha outro.', 'Esse nome é reservado. Escolha outro.', 'Gestão de equipe é só do Dono.', 'Informe usuário válido, cargo válido, senha ', 'Já existe funcionário com esse nome ', 'Já existe jogador com esse nick. ', 'Limite diário de {cap} {unit} atingido.', 'Notas devem ser texto de até 1000 caracteres.', 'O motivo parece conter senha/token. ', 'Operador desativado ou cargo alterado. ', 'Operador desativado. Entre de novo.', 'Operador sem permissão.', 'Operador, senha ou código 2FA inválidos.', 'Por segurança, entre novamente na sua conta para ', 'Presente inválido.', 'Quantidade inválida para item (1).', 'Seu acesso mudou. Entre de novo.', 'Validade do presente deve ser de 30 dias.']  # mescla 344: +29 so do painel

# contagens exatas por secao apos o ciclo 7 (page/additional/feature;
# ciclo 7 somou 1 frase multi-aba: page en/es/fr, additional demais;
# ciclo 6 somou 4 na additional dos 10: leave/Google/bot)
CONTAGENS = {
    "en": (321, 298, 1479), "es": (321, 298, 1479), "fr": (321, 298, 1479),  # frente extra: +75 utilidades/cla unico  # Beta 345: +6 feature redesign; Ciclo 9: +3 additional Sakura; Ciclo 8: +3 page +3 additional
    "ru": (22, 609, 1479), "de": (22, 609, 1479), "hi": (22, 609, 1479),  # Beta 345: +6 feature redesign; Ciclo 9: +3; Ciclo 8: +6
    "zh": (23, 1724, 351), "uk": (23, 1724, 351),  # Beta 345: +6 additional redesign; Ciclo 9: +3; Ciclo 8: +6
    "tr": (23, 1724, 351), "ar": (23, 1724, 351),
}


def placeholders(texto):
    return sorted(re.findall(r"\{(\w+)\}", texto))


class Ciclo4I18nTest(unittest.TestCase):
    def test_uniao_igual_nos_10_idiomas(self):
        for lang in LANGS:
            self.assertEqual(len(UNIAO[lang]), 2065, lang)  # frente extra: +75  # Beta 346: +16 clube/termos; Beta 345: +6 redesign Missoes/Titulos/Vitrine; Ciclo 9: +3 Sakura; Ciclo 8: +6; Ciclo 7: +1
            self.assertEqual(UNIAO[lang], UNIAO["en"], lang)

    def test_contagens_por_secao(self):
        for lang in LANGS:
            obtido = tuple(len(DICTS[lang][s])
                           for s in ("page", "additional", "feature"))
            self.assertEqual(obtido, CONTAGENS[lang], lang)

    def test_122_frases_plus4_na_additional(self):
        self.assertEqual(len(FRASES_122), 122)
        for lang in PLUS4:
            for frase in FRASES_122:
                self.assertIn(frase, DICTS[lang]["additional"], (lang, frase))
                valor = DICTS[lang]["additional"][frase]
                self.assertTrue(valor.strip(), (lang, frase))
                self.assertNotEqual(valor, frase, (lang, frase))

    def test_7_frases_kids_abc_elo(self):
        self.assertEqual(len(FRASES_7), 7)
        for frase in FRASES_7:
            self.assertIn(frase, DICTS["fr"]["page"], frase)
            for lang in ("ru", "de", "hi"):
                self.assertIn(frase, DICTS[lang]["additional"], (lang, frase))

    def test_3_mortas_movidas_da_page(self):
        # applyI18nData so le page de en/es/fr: em ru/de/hi a traducao
        # tem de estar na additional e nao pode sobrar copia na page.
        for lang in ("ru", "de", "hi"):
            for frase in MORTAS_3:
                self.assertIn(frase, DICTS[lang]["additional"], (lang, frase))
                self.assertNotIn(frase, DICTS[lang]["page"], (lang, frase))

    def test_8_mensagens_servidor_jogador(self):
        self.assertEqual(len(SERVIDOR_8), 14)
        self.assertIn("Escolha ate {n} itens.", SERVIDOR_8)
        for lang in LANGS:
            for frase in SERVIDOR_8:
                self.assertIn(frase, DICTS[lang]["additional"], (lang, frase))
                valor = DICTS[lang]["additional"][frase]
                self.assertEqual(placeholders(valor), placeholders(frase),
                                 (lang, frase))
            # tetos reais da vitrine (3 ou 4) ja traduzem pelo literal
            self.assertIn("Escolha ate 3 itens.", UNIAO[lang], lang)
            self.assertIn("Escolha ate 4 itens.", UNIAO[lang], lang)

    def test_12_nomes_colecao_brasileira(self):
        self.assertEqual(len(COLECAO_12), 12)
        for lang in LANGS:
            for nome in COLECAO_12:
                self.assertIn(nome, DICTS[lang]["additional"], (lang, nome))
                self.assertNotEqual(DICTS[lang]["additional"][nome], nome,
                                    (lang, nome))
        self.assertEqual(DICTS["en"]["additional"]["Moldura Rio da Capivara"],
                         "Capybara River Frame")
        self.assertEqual(DICTS["en"]["additional"]["Peças Carnaval"],
                         "Carnival Pieces")

    def test_2_frases_novas_do_front(self):
        # Passada final: botao de paginacao Bermuda + aria-label do
        # select de apoio do presente. additional e a secao que
        # localizeStaticPhrase e o walker de aria-label leem nos 10.
        esperado = {
            "en": ("Show more players", "Gift item"),
            "es": ("Mostrar más jugadores", "Artículo del regalo"),
            "fr": ("Afficher plus de joueurs", "Article du cadeau"),
            "ru": ("Показать ещё игроков", "Предмет подарка"),
            "de": ("Mehr Spieler anzeigen", "Geschenkartikel"),
            "hi": ("और खिलाड़ी दिखाएं", "उपहार आइटम"),
            "zh": ("显示更多玩家", "礼物物品"),
            "uk": ("Показати ще гравців", "Предмет подарунка"),
            "tr": ("Daha fazla oyuncu göster", "Hediye öğesi"),
            "ar": ("عرض المزيد من اللاعبين", "عنصر الهدية"),
        }
        for lang in LANGS:
            self.assertEqual(
                DICTS[lang]["additional"]["Mostrar mais jogadores"],
                esperado[lang][0], lang)
            self.assertEqual(
                DICTS[lang]["additional"]["Item do presente"],
                esperado[lang][1], lang)

    def test_34_painel_fora_do_dicionario(self):
        # Decisao registrada (ciclo4-i18n 4.2): mensagem so do painel
        # nao entra no dicionario do jogo.
        self.assertEqual(len(PAINEL_34), 63)
        for lang in LANGS:
            for frase in PAINEL_34:
                self.assertNotIn(frase, UNIAO[lang], (lang, frase))

    def test_placeholders_e_valores_de_tudo(self):
        for lang in LANGS:
            for secao, frases in DICTS[lang].items():
                for frase, valor in frases.items():
                    self.assertEqual(placeholders(valor), placeholders(frase),
                                     (lang, secao, frase))
                    self.assertTrue(valor.strip(), (lang, secao, frase))
                    self.assertNotIn("\ufffd", valor, (lang, secao, frase))


if __name__ == "__main__":
    unittest.main()
