# Especificação de Requisitos e Relatório de Engenharia — Capybara Chess Beta 305

**Versão:** `0.9.0-beta.305`  
**Data:** 2026-12-13  
**Responsável:** Engenharia de Software & QA — Capybara Chess  

---

## 1. Sumário Executivo

A release **Beta 305** resolve bloqueios críticos de jogabilidade contra bots e de equipamento/pré-visualização na Loja, corrige o ciclo de vida do áudio em segundo plano ao sair ou minimizar o aplicativo, reestrutura visualmente os **Diplomas em Papiro** e a **Vitrine de Vidro**, adiciona profundidade **3D com sombras** e novos **efeitos sonoros** em todas as interações principais, e consolida 100% da cobertura de traduções nos 10 idiomas suportados.

---

## 2. Matriz de Requisitos e Rastreabilidade

| ID | Requisito do Produto | Causa Raiz Identificada | Solução Implementada | Arquivos Impactados | Status |
| :--- | :--- | :--- | :--- | :--- | :---: |
| **REQ-305-01** | **Logística de Partidas contra Bots:** Permitir iniciar partidas após escolher ritmo (ex.: `Bullet 1+0`) e bot nomeado (ex.: `Imperador`, `Governador`). | 1) `GAME_ACTIVE_GAMES_MAX = 3` bloqueava novas partidas quando 3 jogos anteriores contra bot ficavam `active` após o usuário sair para o menu; 2) `createBotGameSession()` usava `alert()` (silenciado em WebViews Android), sem estado de carregamento nos botões nem `resize` atrasado no tabuleiro. | 1) Adicionada função `_cleanup_stale_bot_games(conn)` em `_creation_limit_error(conn)` para encerrar automaticamente partidas de bot sem lances (`len(hist) <= 1`) ou ociosas (> 1800s) quando `mode == 'bot'`; 2) `createBotGameSession()` agora usa `credentials: 'same-origin'`, desabilita `#btn-start-bot` e `#btn-start-stockfish` durante a requisição, exibe feedback via `uiToast` e agenda `board.resize()` + `fitPieceLayer()` após 90ms em `setupActiveGame()`. | `blueprints/game.py`, `templates/index.html/index.html` | `[x]` |
| **REQ-305-02** | **Equipar e Pré-visualizar na Loja:** Corrigir botão `Equipar no Perfil` que permanecia verde com `"No seu inventário"` e exibir prévia completa no topo da loja. | 1) `profile_equip` exigia predicado frágil `AND COALESCE(CAST(inventory AS TEXT), '') = COALESCE(?, '')` dentro de transação já protegida por `BEGIN IMMEDIATE` + `begin_scoped_transaction`, gerando `409` falso; 2) `equipItem()` não atualizava `previewShopItem(selectedShopItem)` e `updateLobbyUI()`, além de `purchaseItem()` acessar `entry.id` em tuplas de `shopCatalog`; 3) `#shop-preview-card` não renderizava prévia inline de capas nem de skins de peças. | 1) Removido o predicado frágil de `inventory` no `UPDATE users` de `profile_equip`; 2) `equipItem()` reescrito com `credentials: 'same-origin'`, verificação `res.ok`, sincronização de `applyActiveCosmetics()`, `updateLobbyUI()`, `renderShop()`, `previewShopItem(selectedShopItem)`, `refreshIdentityViews()`, som `'equip'` e `uiToast`; 3) Corrigido `purchaseItem()` para ler `shopCatalog.find(([pid]) => pid === item)`; 4) Adicionado `#shop-preview-skin-inline` e suporte a capas/skins em `previewShopItem()`. | `blueprints/user.py`, `templates/index.html/index.html` | `[x]` |
| **REQ-305-03** | **Pausa Automática de Música ao Sair do App:** Interromper a música do aparelho e a trilha ao minimizar/fechar a aba ou aplicativo. | `pauseMusicForBackground()` pausava apenas `<audio>` (`playlistAudio`), deixando ativo o fallback Web Audio (`playlistWebSource`) e o `audioContext` rodando em segundo plano. | Atualizados `pauseMusicForBackground()` e `resumeMusicOnReturn()` (com listener adicional para o evento `freeze`) para chamar `stopPlaylistWebFallback()` e `audioContext.suspend()` ao sair de foco, retomando corretamente ao retornar. | `templates/index.html/index.html` | `[x]` |
| **REQ-305-04** | **Diplomas em Papiro & Vitrine de Vidro:** Dar formato autêntico de papiro com variações por raridade e vitrine de vidro literal com sombra quando bloqueado. | Diplomas e vitrine eram renderizados como cartões planos comuns sem textura de pergaminho, vidro reflexivo ou silhueta escura para itens bloqueados. | Criadas classes `.diploma-papyrus` (`.papyrus-comum`, `.papyrus-raro`, `.papyrus-epico`, `.papyrus-lendario`, `.papyrus-locked`) e `.glass-vitrine-case` (`.glass-vitrine-sheen`, `.glass-vitrine-shelf`, `.vitrine-slot-lit`, `.vitrine-slot-locked`, `.vitrine-shadow-silhouette`), com gerador `papyrusDiplomaHtml()` e atualização de `renderAchievementsArea()`. | `static/capybara-custom.css`, `templates/index.html/index.html` | `[x]` |
| **REQ-305-05** | **Missões Mais Bonitas, Gráficos 3D com Sombra & Mais Efeitos Sonoros:** Elevar profundidade visual e feedback sonoro no jogo inteiro. | Cartões de missão, botões principais e tabuleiros tinham elevação discreta; faltavam sons dedicados para equipar, moedas, diplomas, vitrine, abas e erros. | Aplicadas sombras 3D e elevação tátil (`.surface`, `.bot-card`, `.bot-card-selected`, `.card-3d`, `.btn-3d`, `#board`); modernizados os cartões de `loadMissions()` com `.card-3d` e barras de progresso; expandido `playEffect()` com os eventos `'coin'`, `'diploma'`, `'equip'`, `'showcase'`, `'tab'` e `'error'`. | `static/capybara-custom.css`, `templates/index.html/index.html` | `[x]` |
| **REQ-305-06** | **Traduções, Comentários em Português & Documentação:** Garantir 100% de tradução nos 10 idiomas, comentários explicativos e checklist formal. | Novas frases de interface precisavam de tradução nos 10 arquivos `static/i18n/*.js` e formalização documental da release. | Adicionadas traduções (`Bloqueado na sombra`, `Item equipado no perfil!`, `Item desequipado!`) nos 10 arquivos de idioma, comentários em português nas funções alteradas, bump para `0.9.0-beta.305` e criação desta especificação + suíte `tests/test_beta305.py`. | `static/i18n/*.js`, `core/config.py`, `tests/test_beta305.py`, `docs/REQUISITOS_BETA305.md` | `[x]` |

---

## 3. Checklist Final de Verificação (QA)

- [x] `REQ-305-01`: Limpeza automática de partidas de bot ociosas/não iniciadas + `createBotGameSession()` robusto e `board.resize()` após 90ms.
- [x] `REQ-305-02`: `profile_equip` sem falso `409` + `equipItem()` e `previewShopItem()` atualizando prévia e estado do botão imediatamente.
- [x] `REQ-305-03`: `pauseMusicForBackground()` interrompe `playlistWebSource` e suspende `audioContext` ao sair do app/aba.
- [x] `REQ-305-04`: Diplomas em papiro com 4 raridades + Vitrine de vidro literal com sombra para bloqueados e iluminação para desbloqueados.
- [x] `REQ-305-05`: Missões com `.card-3d` e barra de progresso + gráficos 3D com sombras + 6 novos efeitos sonoros em `playEffect()`.
- [x] `REQ-305-06`: Cobertura i18n 100% aprovada (`node tests/i18n_coverage_test.js`), versão `0.9.0-beta.305` e suíte `tests/test_beta305.py`.
