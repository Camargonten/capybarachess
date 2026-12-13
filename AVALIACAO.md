# Avaliação de partida — algoritmo (Beta 75)

Documento do desenho da revisão de partida: precisão do Stockfish,
classificação dos lances com minerais e banco de teoria (Livro).
Código: `core/analysis.py` e `core/opening_book.py`.

## Princípios (regras do Gabriel)

- Teoria recebe **Livro**; sem números na classificação; **sem critério
 de sacrifício**.
- Minerais pela **dificuldade de achar o lance** + **queda de chance de
 vitória**: diamante rosa, diamante, diamante preto, rubi, esmeralda,
 ouro, cobre, ferro, carvão, pedra.
- Revisão só no fim da partida, barrinha lateral, seta do melhor lance.

## Motor e precisão da busca

Orçamento total fechado de **42 s** por revisão (protege o timeout do
servidor no Render grátis; partida curta usa menos). Servidor maior
pode ampliar sem editar código, por ambiente (Beta 142, item 379 da
lista 500): `CAPYBARA_ANALYSIS_TOTAL_BUDGET_SECONDS` (5–300),
`CAPYBARA_ANALYSIS_FIRST_PASS_SHARE` (0,10–0,90),
`CAPYBARA_ANALYSIS_FIRST_PASS_MULTIPV` e
`CAPYBARA_ANALYSIS_REFINEMENT_MULTIPV` (1–16, refinamento nunca
abaixo da varredura) e `CAPYBARA_ANALYSIS_MAX_REFINEMENT_SECONDS`
(0,5–10). Valor inválido cai no padrão; mudar o orçamento invalida
o cache calculado com outro orçamento. Duas passadas:

1. **Varredura** (40% do orçamento): todas as posições com MultiPV=5,
  tempo proporcional à complexidade (lances legais/táticos, xeque,
  fase). Teoria recebe 45% do peso, lance único 35%, terminal zero.
  Teto por posição proporcional ao orçamento.
2. **Refinamento** (60%): MultiPV=8 e mais tempo só nas posições
  críticas — mate envolvido, lance fora das linhas principais,
  alternativas empatadas, gap grande (a raridade depende dele),
  perda grande ou perto de limiar de mineral, poucas alternativas
  razoáveis, posição muito tática, posição que a varredura só
  estimou pela heurística (prazo estourado) e a **fronteira de
  saída do livro** — a posição em que o jogador deixa a teoria
  ganha bônus, porque é ali que o 1º lance sem livro é medido
  (Beta 142, item 377 da lista 500). A posição seguinte também pode ser
  refinada (confirma perda/mate). Beta 74: no máximo 32 posições, em
  ordem de criticidade, com concessão mínima acima da busca da 1ª
  passada e distribuição proporcional sem depender da ordem da
  partida nem deixar orçamento sem uso; em partida curta o teto por
  posição sobe até 4 s (Beta 75). O relógio real manda também na
  primeira passada: motor lento encolhe a busca, posição repetida
  reaproveita a avaliação e falha numa posição tenta de novo curto.
  Falha no refinamento mantém a avaliação da varredura, nunca perde
  a revisão.

Stockfish com Threads=2, Hash=64 MB (há até 2 motores no pool; o ganho
vem do tempo adaptativo, não de tabela gigante em servidor de 512 MB),
sem limite de força.

**Perda medida na mesma busca.** A qualidade do lance jogado é comparada
com o melhor lance usando os candidatos MultiPV da *mesma* posição e
busca. Comparar buscas independentes (antes × depois) mistura ruído de
horizonte/profundidade com perda real. A posição seguinte só mede o
lance quando ele ficou fora das linhas devolvidas — e mesmo aí o valor
é limitado ao do melhor lance, para ruído nunca "melhorar" o lance.

**Escala única 0–100 (pontos esperados).** Centipawns viram chance pela
fórmula pública do Lichess
(`50 + 50·(2/(1+e^(−0,00368208·cp)) − 1)`, cp limitado a ±1500).
Mate tem tratamento próprio por distância: mate em 1 ≈ 99,96, mate em
10 ≈ 99,78 (espelhado para mate sofrido) — mate curto vale mais que
mate longo, e qualquer mate forçado fica acima do teto de centipeões
da curva (~99,60), para nunca perder para vantagem sem mate. Candidatos
acima desse teto desempatam pelo cp de quem move e pela ordem do motor.

Cache por partida com `PRECISION_VERSION = 7`: qualquer análise de
algoritmo anterior é ignorada e refeita. O cache também guarda
versão do motor, do livro e do orçamento; trocou qualquer um,
recalcula. No payload de cada lance, `expected_best`/
`expected_played`/`cp_best`/`cp_next_best` são os nomes claros
(esperado do melhor lance, esperado do lance jogado, cp do melhor,
cp do melhor do adversário na posição seguinte); `win_before`/
`win_after`/`cp_before`/`cp_after` seguem como legado para o
frontend atual (Beta 142, item 201 da lista 300).

## Perda efetiva (contexto)

A perda bruta é `esperado(melhor) − esperado(jogado)`, na perspectiva de
quem moveu. A perda **efetiva** contextualiza:

- Escorregar sem cruzar a fronteira do resultado pesa menos:
 98→90 (segue ganho) ×0,45; 85→70 ×0,65; posição já perdida ×0,45–0,65.
- Cruzar fronteira (ganho→igualado, igualado→perdido) pesa cheio.
- **Perder mate forçado** tem piso: 12 (segue ganho), 20 (segue melhor),
 32 (devolveu o jogo). Adiar o mate tem piso menor e proporcional
 (1 lance: 1,6; 2: 3,5; mais: 4). Entregar o mate não sofre piso:
 perda zero e precisão 100.
- **Ceder mate forçado** tem piso: 32 (posição jogável), 20, ou 12
 (já estava perdido). Apressar o próprio mate forçado também tem
 piso moderado (encurtar a resistência em 5+ lances: 6,5).

## Dificuldade de achar o lance (0–100)

- **Gap** para a segunda alternativa: até 55 pontos (gap de 25+ satura).
 É o sinal mais forte: se só um lance funciona, achá-lo é difícil.
- **Escassez** de alternativas razoáveis (a até 2 pontos do melhor):
 1 alternativa = 30, 2 = 22, 3 = 15, 4 = 9, 5 = 5.
- **Complexidade**: lances legais (≥35: +7; ≥25: +5; ≥15: +3) e lances
 táticos captura/xeque (≥8: +3; ≥4: +1,5).
- **Criticidade** (+5): posição igualada (35–65), salvamento (melhor
 abaixo de 35 e segunda abaixo de 20) ou conversão (melhor acima de
 65 e segunda abaixo de 50).

## Minerais (limiares)

Fonte única no código: `MINERAL_LOSS_THRESHOLDS`,
`MINERAL_RARITY_THRESHOLDS`, `NEAR_BEST_*`, `DIFFICULTY_*` e
`MATE_*_FLOORS` em `core/analysis.py` (Beta 142, item 194 da lista
300). Esta tabela só espelha as constantes; divergiu, vale o código.

Primeiro a qualidade (perda efetiva), depois a raridade:

| Perda efetiva | Mineral |
|---|---|
| ≥ 30 | Pedra (capivarada) |
| ≥ 20 | Carvão |
| ≥ 12 | Ferro |
| ≥ 6,5 | Cobre |
| ≥ 3,5 | Ouro |
| ≥ 1,6 (não é o melhor) | Esmeralda |

Sendo o melhor lance (ou mate dado), a raridade vem da dificuldade:
≥72 diamante rosa, ≥55 diamante, ≥35 diamante preto, senão rubi.
Quase-melhor (perda ≤0,75) em posição difícil (dificuldade ≥55) é
diamante preto, nunca acima — e os tetos abaixo valem também para ele
(Beta 75). Tetos de honestidade:

- Lance único/forçado: no máximo **rubi**.
- Recaptura óbvia (capturar de volta com peça de valor compatível):
 no máximo **diamante preto**.
- Melhor defesa ainda sofrendo mate forçado: no máximo diamante preto.

## Precisão

- **Do lance**: fórmula pública do Lichess sobre a perda bruta
  (Beta 290: a efetiva descontava posição decidida por cima da
  saturação da escala — desconto duplo; pisos de mate da efetiva
  seguem via max). Mineral continua na perda efetiva,
 `103,1668·e^(−0,04354·perda) − 3,1669`, limitada a 0–100. Sem ajuste
 arbitrário (o antigo ÷1,1 não existe mais).
- **Da partida**: 50% média ponderada + 50% média harmônica ponderada
  (Beta 290; era 70/30). Forçado só sai da média se o lance jogado
  foi o razoável; perda grande tem peso mínimo; mate sofrido em 1
  pesa 35%, simétrico ao mate dado. Caso fixo: Gabriel x Fish
  (mate em 12) em `tools/eval_benchmark.py` GAME_CASES.
 Peso pela volatilidade das transições vizinhas da barrinha (sem usar
 a queda do próprio lance) e criticidade (posição igualada pesa mais);
 recaptura óbvia pesa 35%. Teoria, lance único e forçado **não entram**
 na média. A harmônica impede que dezenas de lances triviais escondam
 uma capivarada. Partida só de teoria: precisão `null` (não inventa
 número).

## Livro: banco real de aberturas

- **Fonte**: repositório `lichess-org/chess-openings`, arquivos de dados
 `a.tsv`–`e.tsv`, licença **CC0 1.0** (domínio público). Somente os
 TSVs foram lidos e transformados (autorização do Gabriel em
 2026-12-10); nenhum código da fonte foi executado. Gerador:
 `tools/build_opening_book.py` (parse defensivo, cada lance validado
 com python-chess, linha inválida ignorada).
- **Conteúdo**: 3.865 linhas nomeadas de teoria → **7.982 posições**
 únicas (inclui todas as intermediárias), 3.865 posições com ECO/nome,
 profundidade máxima de **36 meios-lances** (18 lances); 159 linhas
 chegam a 20+ meios-lances.
- **Formato**: `core/data/opening_book.tsv.gz`, **99.102 bytes**
 compactado, separado do código. Carregamento preguiçoso, uma vez por
 processo (dezenas de ms; conjunto de ~8 mil EPDs, poucos MB de RAM —
 leve para o Render grátis). Fora do precache do service worker: é
 dado do servidor, o cliente nunca baixa o banco.
- **Detecção por transição teórica**: lance é Livro se a posição
 anterior e a resultante estão no banco (o 1º lance parte da posição
 inicial) — transposição conta, teoria profunda conta (ex.: Najdorf
 Peão Envenenado até 9...Qa3, Ruy Lopez fechada no lance 10). Sair da
 teoria e depois pousar numa posição do banco não transforma o lance
 de retorno em Livro. A revisão mostra ECO + nome da linha nomeada
 mais profunda alcançada em sequência teórica.
- Se o arquivo de dados estiver ausente/corrompido, a análise não
 quebra: cai para os prefixos legados curtos (fallback, não fonte
 principal).

## Limites honestos

- Precisão depende de tempo de motor e CPU: no Render grátis a busca é
 mais lenta que num PC; o orçamento protege o timeout, não iguala um
 Stockfish de desktop por minutos.
- O banco cobre teoria nomeada até onde as linhas vão; continuação
 teórica além do fim da linha nomeada mais profunda volta a ser
 avaliada pelo motor (pode receber mineral, não Livro).
- Nomes de abertura vêm da fonte em inglês (nomes próprios, sem
 tradução inventada); o rótulo "Abertura" da tela está nos 7 idiomas.
- Validação visual/tátil em aparelho real depende do teste do Gabriel.

Beta 145: a heurística sem motor reconhece também o empate
reclamável (50 lances/tripla — entregar a reivindicação ganhando
vale empate, reivindicar perdendo é piso de empate), precifica as
capturas de resposta do adversário (SEE-lite: peça pendurada não sai
"excelente") e o reuso de avaliação entre ocorrências separa
relógio de meios-lances alto (>= 70), para a
avaliação longe do empate não vazar para a ocorrência reclamável.
PRECISION_VERSION 10.

Beta 151: a heuristica sem motor precifica tambem o espeto
silencioso (e raio-X inverso) pelas respostas do adversario, como
garfo (149) e cravada (150). PRECISION_VERSION 16.

Beta 152: a heuristica sem motor precifica tambem a ameaca de
promocao (peao que chega a setima) pelas respostas do adversario,
com recaptura da promocao simulada (defensor cravado nao recaptura).
PRECISION_VERSION 17.

Beta 153: a heuristica sem motor precifica tambem a peca
encurralada sem fuga (atacada com ganho e sem casa segura),
pelas respostas do adversario. PRECISION_VERSION 18.

Beta 154: a heuristica sem motor precifica tambem a ameaca
silenciosa de mate em 1 (lance quieto que ameaca mate na proxima),
pelas respostas do adversario; ameaca paravel nao infla.
PRECISION_VERSION 19.

Beta 155: a heuristica sem motor precifica tambem o ataque
descoberto silencioso com perna de peao (a peca sai da linha da
deslizante ameacando peca e ataca peao, ou o contrario), pelas
respostas do adversario, com teto proprio de 2 por posicao.
Descoberto simples segue sem preco (o alvo foge) e descoberto
duplo so de pecas ja era o garfo da Beta 149, que exclui peao
como alvo; ameaca paravel nao infla. PRECISION_VERSION 20.

Beta 156: a heuristica sem motor precifica tambem o ataque duplo
silencioso com perna de peao (a peca movida ataca dois alvos, um
deles peao), pelas respostas do adversario, com teto proprio de
2 por posicao; e a contra-captura da precificacao nao conta mais
a peca que vai capturar o alvo nem a peca capturada (atacar o
atacante nao defende o peao no papel). Ameaca paravel nao infla.
PRECISION_VERSION 21.

Beta 157: a heuristica sem motor precifica tambem a cravada
relativa explorada por atacante barato (deslizante crava peca na
peca de tras e outra peca barata ataca a da frente: ficar perde
a da frente, sair expoe a de tras), pelas respostas do
adversario, com teto proprio de 2 por posicao. O espeto (151)
exigia ganho capturando a da frente com a propria deslizante,
entao bispo cravando cavalo defendido na torre/dama com peao
atacando o cavalo valia o material parado. Ameaca paravel
(captura do atacante, contra-xeque, contra-ataque) nao infla.
PRECISION_VERSION 22.

Beta 158: a heuristica sem motor precifica tambem o defensor
sobrecarregado (desvio): peca movida (isca) atacada por um unico
defensor que tambem defende outra peca atacada por outra peca de
quem moveu; capturar essa outra apos o desvio precisa ganhar
pelo menos um peao alem da isca, e a isca precisa de recuo
seguro. Defesas que sobrevivem ao desvio (terceiro defensor,
defensor que pousa ainda defendendo) contam; cravados so na
linha da cravada. Ameaca paravel nao infla, teto proprio de 2
por posicao, ultimo gatilho da cadeia. PRECISION_VERSION 23.

Beta 159: a heuristica sem motor precifica tambem a interferencia
(peca quieta se interpoe entre a deslizante adversaria e o alvo
defendido sem fuga nem outra defesa efetiva, com a interposta
defendida e nao mais valiosa que a deslizante), pelas respostas
do adversario, com teto proprio de 2 por posicao. Ameaca paravel
(segundo defensor, contra-captura, contra-xeque) nao infla.
PRECISION_VERSION 24.

Beta 160: a heuristica sem motor precifica tambem a remocao do
defensor unico (a peca movida captura a unica defensora efetiva
de um alvo atacado por outra peca; recapturar perde o alvo,
salvar o alvo perde a capturada), pelas respostas do adversario,
com teto proprio de 2 por posicao. Ameaca paravel (segundo
defensor, defesa nova, contra-captura, contra-xeque) nao infla.
PRECISION_VERSION 25.

Beta 161: a heuristica sem motor precifica tambem o ataque ao
defensor unico (desvio): a peca movida passa a atacar a unica
defensora de um alvo ja atacado por outra peca, capturavel por
troca no minimo igual; ficar perde o defensor e sair abandona o
alvo. Defensor que foge ainda defendendo, segundo defensor,
defesa nova, contra-captura e contra-xeque entram na pior
resposta, entao ameaca paravel nao infla; teto proprio de 2 por
posicao, ultimo gatilho da cadeia. (PRECISION_VERSION sobe na
integracao da beta.)

Beta 162: a heuristica sem motor precifica tambem o ataque duplo
com defesa cruzada (a peca movida ataca um alvo e outro que so o
primeiro defende: salvar o primeiro abandona o segundo, que o
SEE-lite descontava pela defesa que foge), pelas respostas do
adversario, com teto proprio de 2 por posicao, ultimo gatilho da
cadeia. Era o limite documentado do descoberto (Beta 155) e do
ataque duplo (Beta 156). Segundo defensor, defensor que foge
ainda defendendo, defesa nova, contra-captura e contra-xeque
entram na pior resposta, entao ameaca paravel nao infla.
PRECISION_VERSION 27.

Beta 163: a heuristica sem motor precifica tambem a
desobstrucao dupla (a peca movida sai da frente de uma
deslizante propria, que passa a atacar um alvo, e outra peca
ataca um segundo alvo com ganho; era a lacuna do descoberto e
do ataque duplo, que exigiam a propria movida no segundo
alvo), pelas respostas do adversario, teto proprio de 2,
ultimo gatilho. Ameaca paravel nao infla. PRECISION_VERSION 28.

Beta 164: a heuristica sem motor precifica tambem a
desobstrucao com defesa cruzada (a peca movida sai da frente
de uma deslizante propria contra um alvo e o segundo alvo,
atacado por outra peca, so e defendido pelo primeiro; era o
limite da desobstrucao dupla da Beta 163), pelas respostas do
adversario, teto proprio de 2, ultimo gatilho. Ameaca paravel
nao infla. PRECISION_VERSION 29.

Beta 165: a heuristica sem motor precifica tambem a
sobrecarga do defensor da casa de promocao (captura de isca
sem defesa defendida so por quem controla sozinho a casa de
promocao de um peao na setima: recapturar a isca libera a
promocao, bloquear ou fugir mantem a captura), pelas
respostas do adversario, teto proprio de 2, ultimo gatilho.
Segundo controlador, segundo atacante e isca defendida nao
inflam. PRECISION_VERSION 30.

Beta 166: a heuristica sem motor precifica tambem a
desobstrucao en passant (quem bloqueava a linha da
deslizante era o peao capturado en passant, que sai do
tabuleiro sem passar pela origem nem pelo destino; era o
limite documentado das Betas 163/164), pelas respostas do
adversario, teto proprio de 2, ultimo gatilho. Paravel,
segundo defensor e alvo defendido demais nao inflam.
PRECISION_VERSION 31.

Beta 167: a heuristica sem motor precifica tambem o ataque ao
controlador unico da casa de promocao (a peca movida ataca o
unico controlador da casa de promocao de um peao ja na setima
e defende a casa: ficar perde o controlador, bloquear perde o
controlador para quem defende a casa e fugir libera a
promocao; era o limite documentado da isca quieta da Beta 165
e do peao ja na setima da Beta 152), pelas respostas do
adversario, teto proprio de 2, ultimo gatilho. Segundo
controlador, controlador defendido demais, peca movida
pendurada e ameaca paravel nao inflam. PRECISION_VERSION 32.

Beta 168: a heuristica sem motor precifica tambem a remocao
do controlador unico da casa de promocao (a peca movida
captura quem controlava sozinho a casa de promocao de um peao
ja na setima, sem outro controlador aparecer depois: recapturar
sem controlar a casa libera a promocao, e bloquear, defender
de novo ou capturar o peao entram na pior resposta; era o
limite entre a isca defendida pelo controlador da Beta 165 e
o ataque sem captura da Beta 167), pelas respostas do
adversario, teto proprio de 2, ultimo gatilho. Segundo
controlador, controlador descoberto depois da captura, peao
cravado fora da coluna e ameaca paravel nao inflam.
PRECISION_VERSION 33.

Beta 169: a heuristica sem motor precifica tambem a
interferencia na casa de promocao (a peca movida pousa entre
a unica deslizante que controlava sozinha a casa de promocao
de um peao ja na setima e a propria casa, defendida e nao
mais valiosa que a deslizante: capturar a interposta perde a
deslizante na recaptura, que pode ser a promocao capturando,
e nao capturar libera a promocao; era a lacuna entre a
interferencia da Beta 159, que exige peca defendida atras da
interposta, e as Betas 165/167/168, que capturam a isca,
atacam ou removem o controlador), pelas respostas do
adversario, teto proprio de 2, ultimo gatilho. Segundo
controlador, casa ja livre antes, interposta sem defesa ou
mais valiosa que a deslizante, peao cravado fora da coluna e
ameaca paravel nao inflam. PRECISION_VERSION 34.

Beta 170: a heuristica sem motor precifica tambem a
desobstrucao da casa de promocao (peca propria parada na
casa de promocao sai dela e libera o peao da setima), pelas
respostas do adversario, teto proprio de 2, ultimo gatilho.
Controlador presente, casa ja livre e ameaca paravel nao
inflam. PRECISION_VERSION 35. (Registro acrescentado na
Beta 171: a entrada faltava neste arquivo.)

Beta 171: a heuristica sem motor precifica tambem a defesa
cruzada da promocao (as duas pernas do dilema divididas
entre pecas: a movida ataca o controlador unico da casa de
promocao e outra ja defendia a casa, ou a movida passa a
defender a casa e outra ja atacava o controlador; a perna
da movida precisa ser nova neste lance), pelas respostas do
adversario, teto proprio de 2, ultimo gatilho. Segundo
controlador, perna preexistente, peca movida pendurada,
peao cravado fora da coluna e ameaca paravel nao inflam.
PRECISION_VERSION 36.

Beta 172: a outra perna da defesa cruzada da promocao pode
ser peao (limite documentado da Beta 171): peao que ataca o
controlador unico da casa de promocao captura-o com ganho de
pelo menos um peao, e peao que defende a casa captura quem
bloqueia promovendo; a precificacao por respostas decide o
valor. Peao cravado fora da linha e outra perna de rei
seguem fora. PRECISION_VERSION 37.

Beta 173: desobstrucao na defesa cruzada da promocao
(limite documentado da Beta 171): a peca movida nao faz
perna nenhuma, mas sai da frente de deslizante propria,
que passa a atacar o controlador unico da casa de
promocao ou a defender a casa, enquanto outra peca ja
fazia a outra perna. Teto proprio de 2, ultimo gatilho.
PRECISION_VERSION 38.

Beta 174: desobstrucao en passant na defesa cruzada da
promocao (limite documentado da Beta 173): quem bloqueava a
linha da deslizante era o peao capturado en passant, que sai
sem passar pela origem nem pelo destino; a deslizante passa
a atacar o controlador unico da casa de promocao ou a
defender a casa, enquanto outra peca ja fazia a outra perna
e o peao movido nao faz perna nenhuma. Teto proprio de 2,
ultimo gatilho. PRECISION_VERSION 39.

Beta 175: outra perna de rei na defesa cruzada da promocao
(limite documentado das Betas 171-174): o rei ja defendia a
casa de promocao ou ja atacava o controlador unico enquanto
a peca movida faz a outra perna; controlador defendido nao
infla (rei nao captura casa defendida). Teto proprio de 2,
ultimo gatilho. PRECISION_VERSION 40. Seguem fora:
controlador rei, perna de rei criada por desobstrucao/en
passant e promocao so por captura.

Beta 176: a heuristica sem motor precifica tambem a
desobstrucao na defesa cruzada da promocao com rei na outra
perna (limite documentado das Betas 173/175): a peca movida
nao faz perna nenhuma, mas sai da frente de deslizante
propria, que passa a atacar o controlador unico da casa de
promocao enquanto o rei ja defendia a casa, ou a defender a
casa enquanto o rei ja atacava o controlador. Teto proprio
de 2, ultimo gatilho. Segundo controlador, outra peca em
qualquer perna, rei nas duas pernas, controlador defendido,
movida pendurada/fazendo perna, deslizante cravada e ameaca
paravel nao inflam. PRECISION_VERSION 41. Seguem fora:
controlador rei, desobstrucao en passant com rei na outra
perna, peao movido desobstruindo e promocao so por captura.

Beta 177: a heuristica sem motor precifica tambem a
desobstrucao en passant na defesa cruzada da promocao com
rei na outra perna (limite documentado das Betas 174/176):
o peao captura en passant e o peao capturado sai da frente
de deslizante propria, que passa a atacar o controlador
unico da casa de promocao enquanto o rei ja defendia a
casa, ou a defender a casa enquanto o rei ja atacava o
controlador. Teto proprio de 2, ultimo gatilho. Segundo
controlador, outra peca em qualquer perna, rei nas duas
pernas, controlador defendido, peao pendurado/bloqueando,
cravada e ameaca paravel nao inflam. PRECISION_VERSION 42.
Seguem fora: controlador rei, peao movido desobstruindo
sem en passant e promocao so por captura.

Beta 178: a heuristica sem motor precifica tambem o peao
movido desobstruindo na defesa cruzada da promocao com rei
na outra perna (limite documentado das Betas 176/177): o
proprio peao sai da frente de deslizante propria, que passa
a atacar o controlador unico da casa de promocao enquanto o
rei ja defendia a casa, ou a defender a casa enquanto o rei
ja atacava o controlador. Avanco simples ou duplo e captura
comum disparam; en passant segue na Beta 177. Teto proprio
de 2, ultimo gatilho. Segundo controlador, outra peca em
qualquer perna, rei nas duas pernas, controlador defendido,
peao pendurado/ainda bloqueando/chegando a setima, cravada e
ameaca paravel nao inflam. PRECISION_VERSION 43. Seguem
fora: controlador rei, peao chegando a setima desobstruindo
e promocao so por captura.

Beta 179: a heuristica sem motor precifica tambem o peao
chegando a setima desobstruindo na defesa cruzada da
promocao com rei na outra perna (limite documentado da
Beta 178): o peao avanca ou captura ate a setima saindo da
frente de deslizante propria, que passa a atacar o
controlador unico da casa de promocao enquanto o rei ja
defendia a casa. Nao duplica a ameaca de promocao da
Beta 152 (controlador unico captura a dama promovida, ganho
negativo la) e e o ultimo gatilho, com teto proprio de 2.
Segundo controlador, outra peca em qualquer perna, rei nas
duas pernas, controlador defendido, peao cravado/ainda na
linha, casa ocupada e ameaca paravel nao inflam.
PRECISION_VERSION 44. Seguem fora: controlador rei e
promocao so por captura.

Beta 180: a heuristica sem motor precifica tambem a defesa
nova da casa de promocao com o rei adversario como unico
controlador (limite documentado das Betas 165 a 179): a peca
movida passa a defender a casa do peao que ja estava na
setima, e uma perna so basta porque o rei nao captura a dama
promovida em casa defendida, nao bloqueia a casa defendida e
nao captura o peao defendido. Nao duplica a ameaca de
promocao da Beta 152 (la o peao chega a setima neste lance;
aqui quem se move e o defensor) e e o ultimo gatilho, com
teto proprio de 2. Segundo controlador, outra defensora da
casa, defesa preexistente, defensora/peao pendurados, casa
ocupada, controlador que nao e rei com uma perna so, peao ou
defensora cravados, capturar o segundo controlador e ameaca
paravel nao inflam. PRECISION_VERSION 45. Seguem fora: rei
ou peao movidos defendendo a casa, defesa nova por
desobstrucao, captura do segundo controlador e promocao so
por captura.

Beta 181: a heuristica sem motor precifica tambem o rei
movido defendendo a casa de promocao com o rei adversario
como unico controlador (parte do limite documentado da
Beta 180): o rei passa a defender a casa do peao que ja estava
na setima — e, vizinho dela, defende tambem o peao —, e uma
perna so basta porque o rei adversario nao captura a dama
promovida em casa defendida pelo rei, nao bloqueia a casa
defendida e nao captura o peao defendido. Nao duplica a ameaca
de promocao da Beta 152 (la o peao chega a setima neste lance;
aqui quem se move e o rei) nem a Beta 180 (la a defensora
movida nao e o rei), e e o ultimo gatilho, com teto proprio
de 2. Segundo controlador, outra defensora da casa, defesa
preexistente do rei, casa ocupada, controlador que nao e rei
com uma perna so, peao cravado fora da coluna, capturar o
segundo controlador, roque e ameaca paravel (captura do peao
defendido, contra-xeque afastando o rei) nao inflam.
PRECISION_VERSION 46. Seguem fora: peao movido defendendo a
casa, defesa nova por desobstrucao, captura do segundo
controlador e promocao so por captura.

Beta 182: a heuristica sem motor precifica tambem o peao
movido defendendo a casa de promocao com o rei adversario
como unico controlador (limite documentado das Betas 180/181):
o peao pousa na setima defendendo a casa do peao vizinho que
ja estava la, mas a promocao do proprio peao movido esta
parada (casa dele controlada com recaptura), entao a Beta 152
nao precificava e o lance valia o material parado. Guarda
explicita contra duplicar a Beta 152 (se a promocao do peao
movido ja ganhava, quem precifica e ela), e e o ultimo
gatilho, com teto proprio de 2. Segundo controlador, outra
defensora da casa, casa ocupada, controlador que nao e rei
com uma perna so, capturar o segundo controlador, peao
defensor cravado/pendurado, peao vizinho pendurado, en
passant e ameaca paravel (captura do peao vizinho defendido)
nao inflam. PRECISION_VERSION 47. Seguem fora: defesa nova
por desobstrucao, captura do segundo controlador e promocao
so por captura.

Beta 183: a heuristica sem motor precifica tambem a defesa
descoberta da casa de promocao com o rei adversario como
unico controlador (limite documentado das Betas 180 a 182):
a peca que se move estava entre uma terceira peca deslizante
e a casa do peao ja na setima; ao sair da linha, a terceira
peca passa a defender a casa e o rei nao captura a dama
promovida em casa defendida, nao bloqueia a casa defendida
e nao captura o peao defendido. Exige origem estritamente
entre defensora e casa, defensora deslizante que nao se
moveu, nenhuma defensora antes do lance e controlador unico
antes e depois; e o ultimo gatilho, com teto proprio de 2.
Defesa preexistente (inclusive pela peca que sai da linha),
segundo controlador, outra defensora, casa ocupada,
controlador que nao e rei com uma perna so, defensora ou
peao pendurados sem defesa, peca que segue na linha,
capturar o segundo controlador desobstruindo, roque e en
passant nao disparam; ameaca paravel (defensora atacada e
defendida) dispara para precificar, mas nao infla.
PRECISION_VERSION 48. Seguem fora: capturar o segundo
controlador desobstruindo e promocao so por captura.

Beta 184: a heuristica sem motor precifica tambem a defesa
descoberta da casa de promocao quando o lance captura o
segundo controlador (limite documentado da Beta 183): antes
do lance a casa tinha dois controladores efetivos — o rei
adversario e a peca capturada — e o lance a captura ao sair
da linha da defensora, que passa a ser a unica defensora
efetiva da casa do peao ja na setima. Exige controladores
antes exatamente {rei, capturada} e depois so o rei,
capturada adversaria que nao e o rei, nenhuma defensora
antes, defensora deslizante que nao se moveu e origem
estritamente entre defensora e casa; e o ultimo gatilho,
com teto proprio de 2. Nao capturar controlador, capturar
peca que nao controlava a casa, terceiro controlador,
defesa preexistente, peao ou defensora pendurados sem
defesa, sem rei e rei duplicado nao disparam; ameaca
paravel dispara para precificar, mas nao infla.
PRECISION_VERSION 49. Segue fora: promocao so por captura.

Beta 185: a heuristica sem motor precifica tambem a remocao
do controlador unico da diagonal de promocao quando a casa da
frente esta ocupada (promocao so por captura; limite
documentado das Betas 168 e 180 a 184): peao ja na setima com
a frente ocupada por peca comum que nao e o rei, vitima
adversaria nao rei na diagonal e capturada do lance como unico
controlador efetivo da diagonal antes e nenhum depois;
promocao por captura legal se o adversario passasse a vez e
ganho potencial de pelo menos um peao. E o ultimo gatilho, com
teto proprio de 2. Nao capturar controlador, capturar a
propria vitima, segundo controlador, frente vazia, peao
movido, sem rei e rei duplicado nao disparam; ameaca paravel
(controlador defendido recapturando a movida) dispara para
precificar, mas nao infla.
PRECISION_VERSION 50.

Beta 186: remocao do defensor unico com o rei adversario como
unico recapturador e a peca movida defendida precificada
(limite documentado da Beta 160): bispo captura o cavalo unico
defensor da torre atacada pela dama, pousando defendido por
peao com o rei adversario como unico atacante da casa; o rei
nao pode recapturar casa defendida e a torre cai se nao fugir
(0 -> 530 na casa, espelho -530). Sem defesa o rei recaptura
legal e nada dispara; recapturador comum e territorio da
Beta 160; ameaca paravel dispara para precificar, mas nao
infla (-70). E o ultimo gatilho, com teto proprio de 2.
PRECISION_VERSION 51.

Beta 187: a heuristica sem motor precifica tambem o peao
encurralado sem nenhum lance legal (bloqueado na frente e sem
captura) no gatilho de peca encurralada da Beta 153: cavalo que
ataca o peao bloqueado sobe de 550 para 650 na casa (espelho
-650 nas pretas), e a precificacao por respostas decide o valor.
Peao com qualquer lance legal (empurrar, capturar, en passant
ou promover, mesmo para casa atacada) segue sem preco, como na
Beta 153 — sem lance legal nao ha promocao nem en passant para
mudar a conta. PRECISION_VERSION 52.

Beta 188: a heuristica sem motor precifica tambem a captura do
defensor unico do alvo encurralado quando a peca movida nao
ataca o alvo nem cobre fuga dele (limite restante documentado
da Beta 153): bispo que captura o cavalo unico defensor do
bispo encurralado na ultima fileira sobe de 900 para 1130 na
casa (espelho -1130 nas pretas), e a precificacao por respostas
decide o valor. Com recapturador efetivo da peca movida (comum
na Beta 160, rei como unico na Beta 186), com fuga livre, com
segundo defensor, em lance quieto e sem o lance na pilha nao
dispara. PRECISION_VERSION 53.

Beta 189: a heuristica sem motor precifica tambem a remocao
do defensor unico com o rei adversario como unico
recapturador impedido pela defesa quando o atacante so
ataca depois do lance — descoberto pela saida da peca movida
da linha dele ou liberado da cravada ao cair o cravador, que
era o defensor capturado (limite documentado da Beta 186):
cavalo que captura a dama cravadora e unica defensora do
cavalo encurralado sobe de 1720 para 2020 na casa (espelho
-2020 nas pretas), e a precificacao por respostas decide o
valor; bispo que descobre a torre sobre o bispo adversario
com fuga livre dispara para precificar mas nao infla (1000,
espelho -1000). Sem defesa da peca movida o rei recaptura
legal e nada dispara; segundo defensor, atacante ja efetivo
antes (Beta 186), lance quieto e sem o lance na pilha nao
disparam. PRECISION_VERSION 54.

Beta 191: a heuristica sem motor precifica tambem o peao
encurralado COM lances legais, mas com todos os destinos
atacados (limite documentado da Beta 187, que so cobria o peao
sem lance legal): cavalo a6->c5 ataca o peao a4, cujo unico
lance legal (a3) pousa em casa atacada pelo peao b2 — 320 ->
420 na casa (espelho -420 nas pretas), e a precificacao por
respostas decide o valor. Peao com destino nao atacado ou
defendido nao dispara; o peao sem lance legal segue como na
Beta 187 (650). PRECISION_VERSION 56.

Beta 192: a heuristica sem motor precifica tambem o espeto
silencioso com defesa cruzada da peca de tras (limite
documentado da Beta 151, que exigia ganho de pelo menos um
peao nas duas pernas): dama que espeta o peao c4 com o cavalo
d3 atras, defendido so pelo peao, sobe de 480 para 580 na casa
(espelho -580 nas pretas), e a precificacao por respostas
decide o valor. Frente defendida (ganho da frente abaixo de um
peao), segundo defensor da de tras, lance irrelevante e
captura da frente nao disparam neste gatilho; ganho da de tras
de pelo menos um peao segue no espeto comum. PRECISION_VERSION 57.

Beta 193: a heuristica sem motor precifica tambem o ataque
duplo silencioso com defesa cruzada quando a peca movida esta
pendurada (subconjunto que a Beta 162 exclui de proposito, com
o peao como segundo alvo defendido so pelo alvo maior):
cavalo d5 garfando a torre b6 e o peao b4, pendurado no peao
c6, desce de -180 para -500 na casa (espelho +500 nas pretas),
e a precificacao por respostas decide o valor. Movida
defendida segue na Beta 162; segundo defensor do peao, peao
defendido por outra peca e lance irrelevante nao disparam
neste gatilho. PRECISION_VERSION 58.

Beta 200: a heuristica sem motor precifica tambem a
ameaca de mate em 1 criada ao capturar o defensor do mate
sem tocar a zona de perigo do rei (limite documentado da
Beta 154): cavalo a5xb7 toma o bispo que defendia a8 e a
torre a1 ameaca mate na fileira do rei — o lance sobe do
material parado (1590) para mate em 2 (9980; espelho
-9980), e a precificacao por respostas decide o valor.
Segundo defensor do mate, captura comum e lance
irrelevante nao disparam. PRECISION_VERSION 65.

Beta 201: a heuristica sem motor precifica tambem a ameaca
de mate em 1 criada ao capturar o defensor do mate en
passant (limite documentado da Beta 200): peao e5xd6 en
passant toma o peao d5 que defendia e4 e a torre a4 ameaca
mate na coluna do rei — o lance sobe do material parado
(1900) para mate em 2 (9980; espelho -9980), e a
precificacao por respostas decide o valor. A captura
diagonal comum de peao do defensor tambem dispara; segundo
defensor de e4 e en passant sem mate nao disparam.
PRECISION_VERSION 66.

Beta 202: a heuristica sem motor precifica tambem a ameaca
de mate em 1 criada ao capturar o defensor do mate com
qualquer peca (limite documentado da Beta 201: captura comum
de outra peca que ja tocava a zona seguia sem a extensao as
linhas do rei): dama b2xb7 toma o bispo que defendia a8 e ja
ataca e7 — o lance sobe de 1830 para mate em 2 (9980;
espelho -9980), e a precificacao por respostas decide o
valor. Segundo defensor de a8 e lance quieto nao disparam.
PRECISION_VERSION 67. Segue fora: mate ameacado de longe
sem tocar a zona/linhas e sem capturar o defensor.

Beta 203: a heuristica sem motor precifica tambem a ameaca
de mate em 1 de longe na fileira do rei (limite documentado da
Beta 154): a movida deslizante que ataca a fileira sem tocar a
zona (dama b2-a1 ameacando mate em a8) e a deslizante
descoberta que ataca a fileira (bispo sai da coluna a, torre
a1 ameaca Ra8#) — os lances sobem do material parado (1200 e
1130) para mate em 2 (9980; espelhos -9980), e a precificacao
por respostas decide o valor. Segundo defensor e lance quieto
sem mate nao disparam. O recorte e so a fileira pelo custo
medido (2,3% da movida deslizante, 0,6% da descoberta nos
quietos; custo total inalterado na mesma amostra).
PRECISION_VERSION 68. Segue fora: mate de longe na coluna ou
na diagonal do rei sem tocar a zona e sem capturar o defensor.

Beta 204: a heuristica sem motor precifica tambem a ameaca
de mate em 1 de longe na coluna do rei (limite documentado
da Beta 203): a movida deslizante que ataca a coluna sem
tocar a zona (dama a8-h8 ameacando mate em g8) e a
descoberta que ataca a coluna (bispo sai da fileira 8, torre
a8 ameaca Rg8#) — os lances sobem do material parado para
mate em 2 (9980; espelhos -9980), e a precificacao por
respostas decide o valor. Segundo defensor e lance quieto
sem mate nao disparam. PRECISION_VERSION 69. Segue fora:
mate de longe so na diagonal do rei sem tocar a
zona/linhas e sem capturar o defensor.

Beta 205: a heuristica sem motor precifica tambem a ameaca
de mate em 1 de longe na diagonal do rei (limite documentado
da Beta 204): a movida deslizante que ataca a diagonal sem
tocar a zona/linhas (dama a8-c8 ameacando mate em c5, casa
coberta pelo bispo) e a descoberta que ataca a diagonal
(cavalo sai de d2, bispo c1 ameaca a casa e3 coberta pela
dama) — os lances sobem do material parado (2280) para mate
em 2 (9980; espelhos -9980), e a precificacao por respostas
decide o valor. Segundo defensor e lances quietos sem mate
nao disparam. O recorte e o espelho da fileira/coluna pelo
custo medido (5,0% das movidas quietas deslizantes atingem
so a diagonal; custo total inalterado na mesma amostra,
93,0 -> 94,0 ms/posicao).
PRECISION_VERSION 70. Segue fora: mate de longe em casa
fora das linhas do rei (salto de cavalo) sem tocar a
zona/linhas/diagonal e sem capturar o defensor.

Beta 206: a heuristica sem motor precifica tambem a
ameaca de mate em 1 criada ao capturar o defensor do mate
de cavalo (limite documentado da Beta 205): torre b1xb5
toma o cavalo de b5 que defendia d6 (anel de cavalo do rei
em e8, fora das linhas dele; a capturada nao atacava
linha nenhuma do rei) — o lance sobe de 1350 para mate em
2 (9980; espelho -9980), e a precificacao por respostas
decide o valor. Segundo defensor de d6 e lance quieto nao
disparam. PRECISION_VERSION 71. Segue fora: mate de longe
sem tocar a zona, as linhas, a diagonal ou o anel do rei
e sem capturar o defensor.

Beta 207: a heuristica sem motor precifica tambem a ameaca
de mate em 1 de longe por deslizante distante quando o
candidato ja era relevante pela zona do rei (limite
documentado da Beta 206): cavalo e5-d7 cobre f8 e a torre h1
fecha em h8; dama a4-b4 cobre e7/f8 e o bispo e2 fecha em h5
— a geracao na copia de conferencia inclui as deslizantes
que miram as linhas do rei sempre que a copia roda, e a
precificacao por respostas decide o valor (720/-330; ameaca
paravel nao infla para mate; espelho -540). Segundo defensor
de h8 e lances quietos sem mate nao disparam.
PRECISION_VERSION 72. Segue fora: candidato que nao toca
zona/linhas/diagonal/anel nem captura o defensor mesmo
criando o mate, e mate por avanco de peao que nao e a movida
e nao ataca a zona.

Beta 208: a heuristica sem motor precifica tambem a ameaca
de mate em 1 descoberto quando a peca que sai da linha nao
ataca zona/linha nenhuma do rei na posicao atual (limite
documentado da Beta 207): cavalo em b8 bloqueando a torre a8
sai (b8a6) e a torre fecha a fileira no rei em g8 — a copia
de conferencia agora gera as pecas de quem moveu entre uma
deslizante propria e o rei adversario sempre que a copia
roda, e a precificacao por respostas decide o valor (mate
em 2, 9980; espelho -9980 ponta a ponta). Segundo
bloqueador na fileira e lances quietos sem mate nao
disparam. PRECISION_VERSION 73. Segue fora: candidato que
nao toca zona/linhas/diagonal/anel nem captura o defensor
mesmo criando o mate, e mate por avanco de peao que nao e a
movida e nao ataca a zona.


Beta 209: a heuristica sem motor precifica tambem a
ameaca de mate em 1 por promocao de peao nos dois casos
que faltavam (limites documentados da Beta 208): peao
que pousa na setima fileira relativa entra na relevancia
quando a casa de promocao cai na fileira, coluna ou
diagonal do rei (peao em a7 contra rei em g8 ataca so b8,
fora da zona, mas a8 e a fileira do rei), e na copia de
conferencia os peoes de quem moveu sempre geram lances —
promocao de peao que nao e o movido e nao ataca a zona
(a7-a8=D) agora e gerada e conferida lance a lance, com
o valor decidido pelas respostas (mate em 2, 9980;
espelhos -9980). Promocao bloqueada por torre, setima
sem promocao nas linhas e quietos sem mate nao disparam.
Custo sem mudanca medida na amostra (86,5 ms/posicao com
a geracao de peoes contra 86,4 ms/posicao sem ela, 30
posicoes seed 209). PRECISION_VERSION 74. Segue fora:
candidato quieto que nao toca zona/linhas/diagonal/anel,
nao captura o defensor e nao e peao chegando a setima
com promocao nas linhas mesmo criando o mate (ex.:
bloqueia longe a interposicao do defensor), e mate de
peao so gerado quando a copia ja roda por outro ramo.


Beta 210: a heuristica sem motor precifica tambem a ameaca
de mate em 1 por promocao quando o peao de quem moveu ja
esta na setima fileira relativa com a casa de promocao na
fileira, coluna ou diagonal do rei — antes a copia de
conferencia so rodava por outro ramo de relevancia, entao
lance quieto irrelevante (cavalo b1-c3) com peao em a7
valia o material parado (620) embora a7-a8=D# fosse mate
em 1. Agora o peao na setima liga a copia para qualquer
candidato e a promocao e conferida lance a lance (mate em
2, 9980; espelhos -9980). Promocao bloqueada por torre,
promocao fora das linhas, peao so na sexta e interposicao
em e8 nao disparam. Custo medido na amostra seed 210
(995 chamadas ao gatilho): 276,8 ms antes contra ~288 ms
depois (+0,011 ms/chamada, so a varredura dos peoes nos
candidatos irrelevantes). PRECISION_VERSION 75. Segue
fora: candidato quieto que bloqueia longe a interposicao
do defensor e mate por avanco de peao nao-movido que nao
promove, quando o candidato e irrelevante. O teto
preexistente de 2 ameacas de mate precificadas por posicao
segue valendo.

Beta 211: o limite de peao fecha — peao de quem moveu na
sexta fileira relativa com a casa de promocao nas linhas
do rei tambem liga a copia com candidato irrelevante, e o
avanco para a setima (sem promover) e conferido lance a
lance (cavalo g1-h3 com peao em b6: b6-b7# vale 9980 pelas
respostas e ponta a ponta; espelho -9980). Peao so na
quinta, avanco bloqueado, promocao fora das linhas e
avanco sem mate nao disparam. PRECISION_VERSION 76. Segue
fora: candidato quieto que bloqueia longe a interposicao
do defensor, quando nao toca zona/linhas/diagonal/anel,
nao captura o defensor e nao ha peao de quem moveu na
sexta/setima com promocao nas linhas. O teto preexistente
de 2 ameacas de mate precificadas por posicao segue
valendo. Evidencia: tests/test_beta211_eval.py.

Beta 212: o mesmo vale para o peao de quem moveu na quinta
fileira relativa com a casa de promocao nas linhas do rei —
o avanco para a sexta (sem promover) e conferido lance a
lance na copia (cavalo g1-h3 com peao em a5: a5-a6# vale
9980 pelas respostas; espelho -9980 pelas respostas e ponta
a ponta). Peao so na quarta, avanco bloqueado, promocao
fora das linhas e avanco sem mate nao disparam.
PRECISION_VERSION 77. Segue fora: candidato quieto que
bloqueia longe a interposicao do defensor, quando nao toca
zona/linhas/diagonal/anel, nao captura o defensor e nao ha
peao de quem moveu na quinta/sexta/setima com promocao nas
linhas. O teto preexistente de 2 ameacas de mate
precificadas por posicao segue valendo. Evidencia:
tests/test_beta212_eval.py.

Beta 213: o mesmo vale para o peao de quem moveu na quarta
fileira relativa com a casa de promocao nas linhas do rei —
o avanco para a quinta (sem promover) e conferido lance a
lance na copia (cavalo g1-h3 com peao em a4: a4-a5# vale
9980 pelas respostas e ponta a ponta; espelho -9980).
Peao so na terceira, avanco bloqueado, promocao fora das
linhas e avanco sem mate nao disparam. PRECISION_VERSION
78. Segue fora: candidato quieto que bloqueia longe a
interposicao do defensor, quando nao toca
zona/linhas/diagonal/anel, nao captura o defensor e nao ha
peao de quem moveu na quarta/quinta/sexta/setima com
promocao nas linhas. O teto preexistente de 2 ameacas de
mate precificadas por posicao segue valendo. Evidencia:
tests/test_beta213_eval.py.

Beta 214: o mesmo vale para o peao de quem moveu na terceira
fileira relativa com a casa de promocao nas linhas do rei —
o avanco para a quarta (sem promover) e conferido lance a
lance na copia (cavalo g1-h3 com peao em a3: a3-a4# vale
9980 pelas respostas e ponta a ponta; espelho -9980).
Peao so na segunda, avanco bloqueado, promocao fora das
linhas e avanco sem mate nao disparam. PRECISION_VERSION
79. Segue fora: candidato quieto que bloqueia longe a
interposicao do defensor, quando nao toca
zona/linhas/diagonal/anel, nao captura o defensor e nao ha
peao de quem moveu na terceira/quarta/quinta/sexta/setima
com promocao nas linhas. O teto preexistente de 2 ameacas
de mate precificadas por posicao segue valendo. Evidencia:
tests/test_beta214_eval.py.
tests/test_beta214_eval.py.

Beta 215: o mesmo vale para o peao de quem moveu na segunda
fileira relativa com a casa de promocao nas linhas do rei —
o avanco para a terceira (sem promover) e conferido lance a
lance na copia (cavalo g1-h3 com peao em a2: a2-a3# vale
9980 pelas respostas e ponta a ponta; espelho -9980).
Peao so na primeira, avanco bloqueado, promocao fora das
linhas e avanco sem mate nao disparam. PRECISION_VERSION
80. Segue fora: candidato quieto que bloqueia longe a
interposicao do defensor, quando nao toca
zona/linhas/diagonal/anel, nao captura o defensor e nao ha
peao de quem moveu na segunda/terceira/quarta/quinta/sexta/
setima com promocao nas linhas. O teto preexistente de 2
ameacas de mate precificadas por posicao segue valendo.
Evidencia: tests/test_beta215_eval.py.

Beta 216: cavalo de quem moveu ja pronto para o salto do
mate no anel do rei (casa vazia do anel apoiada por outra
peca de quem moveu e sem ataque do adversario) liga a
copia do mate quieto mesmo com candidato irrelevante —
o salto e conferido lance a lance na copia (cavalo e4
pronto para d6# vale 9980 pelas respostas; espelho -9980
ponta a ponta). Sem apoio, casa ocupada, casa defendida
pelo adversario ou cavalo longe nao disparam.
PRECISION_VERSION 81. Segue fora: candidato quieto que
bloqueia longe a interposicao do defensor, quando nao
toca zona/linhas/diagonal/anel, nao captura o defensor,
nao ha peao de quem moveu na segunda..setima com promocao
nas linhas e nao ha cavalo pronto para o anel. O teto
preexistente de 2 ameacas de mate precificadas por posicao
segue valendo. Evidencia: tests/test_beta216_eval.py.

Beta 217: deslizante de quem moveu ja pronta para o mate
na zona de perigo (casa vazia da zona apoiada por outra
peca de quem moveu e sem ataque do adversario) liga a
copia do mate quieto mesmo com candidato irrelevante — o
mate e conferido lance a lance na copia (torre e1 pronta
para Te8# vale 9980 pelas respostas; espelho -9980 ponta
a ponta). Sem apoio, casa ocupada, casa defendida pelo
adversario ou deslizante longe nao disparam.
PRECISION_VERSION 82. Segue fora: candidato quieto que
bloqueia longe a interposicao do defensor, quando nao
toca zona/linhas/diagonal/anel, nao captura o defensor,
nao ha peao de quem moveu na segunda..setima com promocao
nas linhas, nao ha cavalo pronto para o anel e nenhuma
deslizante pronta para a zona. O teto preexistente de 2
ameacas de mate precificadas por posicao segue valendo.
Evidencia: tests/test_beta217_eval.py.

Beta 221: peao de quem moveu na fileira inicial ja pronto
para o avanco duplo para a casa das linhas do rei (casa do
meio e casa do destino vazias na fileira, coluna ou
diagonal) liga a copia do mate quieto mesmo com candidato
irrelevante — o avanco e conferido lance a lance na copia
(peao a2 pronto para a4# contra o rei b5 vale 9980 pelas
respostas; espelho -9980 ponta a ponta). Avanco duplo
bloqueado no meio ou no destino, peao longe das linhas ou
avanco sem mate nao disparam.
PRECISION_VERSION 86. Segue fora: candidato quieto que
bloqueia longe a interposicao do defensor, quando nao
toca zona/linhas/diagonal/anel, nao captura o defensor,
nao ha peao de quem moveu na segunda..setima com promocao
nas linhas, nenhum peao pronto para avancar as linhas nem
para o avanco duplo as linhas, nao ha cavalo pronto para o
anel, nenhuma deslizante pronta para a zona nem para as
linhas e nenhum cavalo pronto para as linhas. O teto
preexistente de 2 ameacas de mate precificadas por posicao
segue valendo (nas brancas o ponta a ponta segue no
material). Evidencia: tests/test_beta221_eval.py.


## Benchmark fixo (Beta 223)

Foco novo das rodadas (decisao do Gabriel em 2026-12-12): a
avaliacao so ganha padrao novo quando o benchmark mostrar erro
real. A bateria fixa fica em `tests/test_beta223_eval.py`
(posicoes com esperado provavel pelas regras, avaliadas pela
heuristica sem motor) e a comparacao offline com Stockfish
profundo em `tools/eval_benchmark.py` (binario local via
`STOCKFISH_PATH` ou candidatos de `core/config.py`; sem
binario, a ferramenta avisa e nao inventa numero).

Limites documentados pela bateria (comportamento travado no
teste; corrigir exige atualizar a bateria junto):

- sacrificio em dois lances (Greek gift Bd3xh7+) so no
  SEE-lite (-130) na heuristica de fallback, embora o
  Stockfish profundo avalie a posicao como vencida (+668);
  mate em 2 por xeque com resposta forcada (Qd8+ Rxd8 Rd8#)
  e precificado (mate=2) e esta travado na bateria;
- garfo de cavalo em dama+torre sob o teto de ameacas da
  posicao vale o material parado, embora o gatilho isolado
  `_quiet_fork_threat` dispare.

## Bateria ampliada (Beta 225)

Cinco casos novos provaveis pelas regras entraram na bateria
fixa (18 no total), sondados um a um com o mate verificado
por python-chess antes de cobrar da heuristica: mate en
passant (descoberto de torre), mate de roque descoberto,
mate afogado em 2 com sacrificio Qg8+ Rxg8 Nf7#, mate de
promocao a cavalo e armadilha de afogamento (o lance que
afoga vale cp 0). Espelhos das pretas travados em
tests/test_beta225_eval.py. Nenhum divergiu do esperado
pelas regras: nenhum padrao novo entrou e PRECISION_VERSION
segue 87 (caches existentes continuam validos).

## Beta 226 — benchmark rerodado e livro com proveniência

A bateria fixa seguiu verde sem mudança de padrão:
`tools/eval_benchmark.py --strict` com 18/18 posições prováveis
pelas regras e 0 divergências (sem binário Stockfish local
nesta VM, a comparação profunda segue pulada com aviso, como
nas Betas 223–225). PRECISION_VERSION segue 87 e os limites
documentados (Greek gift em dois lances só no SEE-lite, garfo
de cavalo sob o teto de ameaças) seguem travados na bateria.

Nesta rodada o livro de aberturas ganhou proveniência
reproduzível (500#406 fechado): reconstruído dos TSVs CC0 de
lichess-org/chess-openings no commit fixado
48a8c0e733facfdc9a3723fe882e51ec28014074, o conteúdo saiu
idêntico ao anterior (7982 linhas de posição, 3865 nomeadas,
0 diferenças) — o arquivo novo só difere pela linha
`commit_fonte=` no cabeçalho. BOOK_SOURCE registra o commit e
o checksum esperado foi atualizado junto
(tests/test_beta226_book.py). Nenhuma posição de teoria mudou,
logo nenhuma classificação de livro muda.

## Beta 240 — bateria 39 → 44, sem mudança de padrão

Cinco casos novos prováveis pelas regras entraram em
`tools/eval_benchmark.py` (sondados um a um com python-chess
antes de cobrar da heurística): cavalo toma torre deixando
KN insuficiente (cp 0), promoção mate a1=D# das pretas e
torre mate d1 das pretas (mate=-1), peão preto toma torre
(cp -100) e promoção a1=D com xeque das pretas (cp -900).
`--strict` verde com 44/44 e 0 divergências; nenhum padrão
novo entrou e PRECISION_VERSION segue 87 (caches existentes
continuam válidos). Sem binário Stockfish nesta VM, a
comparação profunda segue pulada com aviso.
Evidência: tests/test_beta240_eval.py.
