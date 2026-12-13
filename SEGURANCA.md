# Auditoria de segurança — Capybara Chess (Beta 96, atualizado na Beta 139)

> Atualização Beta 139: linhas do checklist abaixo foram corrigidas
> onde o código já tinha mudado (método de hash pinado, rehash no
> login, força da SECRET_KEY, statement_timeout, request_id,
> ProxyFix condicional, Dependabot + pip-audit/SBOM, quick_check
> periódico, NOTICE.md). O histórico da Beta 96 segue no fim.

Auditoria de 2026-12-10 sobre a Beta 95, em 5 frentes somente-leitura
(auth/sessão, partidas/economia, social/clubes, core/engine, frontend),
com correções aplicadas na Beta 96 marcadas. Só é "falha confirmada" o
que segue da leitura do código/teste; suspeita está marcada como tal.

## Resumo

Base acima da média para jogo indie: hash moderno (scrypt Werkzeug),
dummy anti-timing, remember-token revogável com hash no banco, CSRF +
same-origin, headers completos, fail-closed de SECRET_KEY/banco,
autorização por participante consistente e nenhuma injeção SQL
confirmada (binds sempre; SQL dinâmico só com whitelist interna).
Os riscos maiores são econômicos/anti-cheat por regra e de operação
(backup, dependências), não de invasão clássica.

## Checklist de requisitos

| Requisito | Status | Evidência / risco / correção |
|---|---|---|
| Hash de senha forte | Atende | scrypt padrão Werkzeug (auth.py); método pinado `PASSWORD_HASH_METHOD='scrypt'` (core/security.py) |
| Senha legada texto puro | Parcial | Boot/login migram (db.py, auth.py); rehash no login quando o hash é fraco (auth.py); prefixo pbkdf2: falso nunca migra |
| Força de senha | Parcial | 7–128 + símbolo (security.py); `!!!!!!!` passa, sem blocklist |
| Rate limit login/cadastro | Parcial | 5–10/min, mas em memória: reciclagem do gunicorn zera |
| Lockout de falhas | Parcial | 5 IP+nick / 20 nick em 15min; bloqueio duro permite DoS contra vítima; sem CAPTCHA |
| Sessão | Parcial | clear ao logar, auth_version por requisição; cookie copiado sobrevive ao logout; 180 dias deslizantes sem timeout ocioso |
| Remember-token | Atende | 32 bytes, SHA-256 no banco, rotação com graça 60s que só encurta (verificado: reuso não estende), teto de sessões; sem detecção de reuso/aparelho. Beta 116: expires_at fail-closed, revogações CAST. Beta 120: poda com graça de 60 s + trava por usuário; logout só-remember revoga sem restaurar; homóglifos recusados por esqueleto confusável; farm doar+reset fechado (top-up 1x/24h) |
| CSRF | Atende c/ ressalva | Token por sessão + same-origin; login/cadastro isentos do token |
| Cookies | Atende (B96) | HttpOnly+Lax; COOKIE_SECURE=false em produção agora não sobe |
| CSP | Parcial | default self/object none/frame none, mas script unsafe-inline + CDNs inteiras, img https: qualquer |
| HSTS/XFO/nosniff/Referrer | Atende c/ ressalva | security.py; HSTS depende de is_secure/proxy |
| OAuth Google | Atende c/ ressalva | email_verified estrito, vínculo exige auth fresca, sub único; sem PKCE explícito |
| Enumeração de usuários | Parcial | Login genérico; cadastro 409 enumera (nick é público no ranking) |
| Segredos no código | Atende c/ ressalva | Nenhum literal; SECRET_KEY com força/entropia (core/config.py); ADM só via env; promos escassas no fonte (constants.py) — mover p/ env/DB |
| CDN/SRI | Não atende | 6 recursos externos sem integrity; script aplicar_sri.py existe e nunca foi aplicado; Tailwind Play dinâmico |
| XSS armazenado | Atende | escapeHtml/innerText nos campos sociais; residual era ID cru em onclick — corrigido B96 (safeId) |
| XSS DOM | Parcial→melhor | IDs/ratings crus em template corrigidos B96; URL de avatar/skin sem allowlist segue na lista |
| SQL injection | Atende | Binds sempre; LIKE escapa curingas; dinâmico só whitelist |
| Tradutor PostgreSQL | Parcial | sslmode=disable remoto agora forçado a require (B96); statement_timeout 30s + lock_timeout 10s (core/db_postgres.py); suíte PG só parcial no CI |
| IDOR/autorização | Atende c/ ressalva | Sub-recursos escopados; vazamentos são payload amplo p/ não-membro de clube público |
| Anti-cheat oráculo | Parcial→melhor | PvP/rated/clássica e conta alternativa (posição exata) bloqueados; B96 bloqueia também selo em jogo; sucessora e restore seguem na lista |
| Lance ilegal/relógio | Parcial | Servidor valida lance; graça de bandeira + crédito de lag autodeclarado seguem na lista |
| Economia/farm | Parcial→melhor | Moedas PvP ≥10 meios-lances; B96 idem bot e empate do bot; rating por link com resign imediato, diminishing por par e teto diário seguem na lista |
| Takeback rated | Atende (B96) | PvP rated/Bermuda não volta lance |
| Rate limit/DoS geral | Parcial | Por usuário-ou-IP, em memória, sem orçamento global de engine nem limite por alvo |
| Upload de imagem | Atende (B96) | Só png/jpeg/webp, 1MB, 4096px; whitelist de segmentos/chunks (Beta 117: WebP só VP8X/VP8 /VP8L/ALPH/ANIM/ANMF; JPEG com dois SOF recusado), sem EXIF/XMP/COM/APNG; autenticar antes de processar |
| Headers/cache | Parcial | no-store amplo; immutable em asset sem ?v= |
| Vazamento erro/log | Atende c/ ressalva | Erros genéricos; handler genérico com request_id (xadrez.py) |
| Proxy forjado | Parcial | ProxyFix só com TRUST_PROXY/Render; ALLOWED_HOSTS opcional |
| Dependências | Parcial | Diretas pinadas; transitivas sem lock/hash, Dependabot semanal + pip-audit/SBOM no CI + CodeQL (Beta 139); imagem/apt sem digest/versão e lock/hash seguem |
| Container | Atende c/ ressalva | USER nobody, só arquivos necessários; pip como root sem hashes |
| Recuperação/MFA/sessões | Não atende | Sem reset por e-mail, MFA/passkey, lista de aparelhos, desvincular Google |
| Backup/persistência | Não atende | Backup SQLite testável via scripts/backup_sqlite.py (Beta 139); restore PG no provedor segue do dono; quick_check periódico do SQLite; DATABASE_URL PG ainda pendente no Render |
| Moderação/bloqueio | Não atende | Sem block/report em chat/clube/guerra/presente |
| Licenças | Não atende | NOTICE.md existe; LICENSE do código próprio é decisão do autor; Stockfish e python-chess são GPLv3, livro CC0 |

## Anti-pirataria realista (web)

Código do cliente, puzzles, gambitos e skins são públicos por desenho:
qualquer pessoa baixa o JS e os assets; ofuscar não protege e não deve
ser vendido como proteção. O que protege o jogo é o servidor: moedas,
inventário, rating, selos e progresso só valem se o backend validar —
e é onde as correções anti-farm/oráculo atuam. Para cópia de assets,
o caminho honesto é licença clara (LICENSE/NOTICE), marca d'água/
assinatura discreta nos assets originais e rate-limit contra raspagem
em massa. Não dá para impedir alguém de clonar a aparência; dá para
impedir que o clone tenha as contas, o ranking e a economia reais.

## Falhas confirmadas corrigidas na Beta 96

1. Corpo JSON não-objeto derrubava 52 rotas social/user (500).
2. Oráculo de análise com selo de bot em jogo.
3. Farm de moedas/empate instantâneo contra bot.
4. Takeback PvP rated/Bermuda rebobinando posição e relógios.
5. IDs crus de payload em onclick (XSS DOM potencial).
6. Avatar com COM/APPn/iCCP/APNG/polyglot e processamento antes de autenticar.
7. COOKIE_SECURE=false e bool de ambiente com typo em produção.
8. sslmode=disable remoto / ?host= remoto tratado como local.
9. Promo unlock_all reduzindo saldo de quem tinha mais.
10. Follow sem campo desfazendo follow; CSV com fórmula após espaço.
11. Helpers sanitize/engine aceitando bool/underscore/bytes/memoryview/surrogate.

O restante está itemizado em MELHORIAS_500.md com status [ ].
12. Join de bot devolvia spectator a convidado/terceiro (o /state recusava
    a tela em seguida) — join de bot ativa só para jogadores/criador (Beta 104).
13. Dica aceitava rating do cliente (motor até 3000) e entregava lance de
    posição já mudada — força do bot_rating gravado + FEN reconferido (Beta 104).

## Nota Beta 121

Farm de alts: cadastro/login/promo com balde de rate-limit por IP
(alem do balde do usuario) e moedas iniciais travadas por 24h para
presente/doacao; auth_version corrompida nao impede mais revogar
sessoes (versao saneada+1 em Python); homoglifos latinos IPA/
small-caps no esqueleto confusavel e bio com a mesma regra do nome;
amizade/presente/desafio/clube com expiracao, tetos e cooldowns.
Conta Google nova nao ganhava a marca de moedas iniciais (criacao em
xadrez.py) — corrigido na Beta 122 (mesma marca do cadastro com senha).

## Nota Beta 128

Destinatario social com caixa/acento diferente resolve para o
username canonico (NFC+casefold, como o login) em amizade,
presente, desafio direto, mensagem e remover amigo, com a
checagem de auto-acao repetida apos canonicalizar; remover sem
linha apagada responde 404. Settings rejeita campo desconhecido
antes de gravar (whitelist fixa de colunas). Guardas de aborto/
empate/takeback pelo valor observado e cooldown de revanche
recusada fecham sucesso falso e spam pos-recusa.

## Nota Beta 133

Conta fantasma nao vira amizade, nao recebe mensagem, nao aceita
desafio e nao herda/recebe lideranca de clube; google_sub corrompido
('0'/'false'/curto) nao conta como vinculo Google (bandeira, online,
reset/delete); avatar so carrega data:image do formato gravado ou
/static proprio (URL externa legada nao rastreia quem ve ranking/
perfil); chat de guerra restrito ao elenco em guerra ativa; item de
missao so consome claim com o item presente no inventario relido.

## Nota Beta 134

Senha/codigo de clube tem lockout por IP+alvo (10 falhas/15 min,
em memoria por processo) alem do rate por IP; clube nao-publico
nao expoe metadados internos na lista para nao-membro;
ADM_PROMO_CODE com menos de 16 caracteres e recusado no boot
(codigo curto ja configurado para de valer ate trocar a variavel);
reset/delete respondem com Clear-Site-Data e sem regravar cookie
remember, como o logout; /state de estranho nao consulta
avatar/ratings antes do 403.

## Beta 135 — decisoes documentadas (500#37/38/43/64)
- Login/cadastro/Google sem token CSRF de sessao: Origin/Sec-Fetch
  cruzados sao barrados (403) e corpo form simples nao parseia o
  JSON exigido; ausencia de Origin e cliente nao-navegador.
- Escritas de convidado sem CSRF de sessao: identidade vem do
  cookie assinado de convidado, nome do cliente e ignorado e
  cross-origin e barrado; convidado nunca age como conta.
- Escopo Google `profile` fica: `name` gera o nick e `locale` o
  pais/bandeira; `picture` nao e lido.

## Nota Beta 288 — revisão EOL das libs de CDN (500#56)
Inventário conferido no template (todas com versão exata pinada,
nenhuma @latest flutuante):
- jQuery 3.7.1 (code.jquery.com): SRI sha256 oficial já pinado
  desde a Beta 142; re-download da Beta 288 bateu com o pin.
  Exige-se >= 3.4.1 para o chessboard.js — satisfeito.
- chessboard.js 1.0.0 (@chrisoakman/chessboardjs, unpkg): é a
  ÚNICA versão publicada (2019); o autor declarou em dez/2022
  que foca no sucessor chessboard2. Não há versão mais nova
  para atualizar — migrar ao chessboard2 é redesenho de UI,
  fora do escopo seguro de uma rodada. Risco residual baixo:
  lib só de apresentação, sem lógica de regras nem rede.
- chess.js 0.10.2 (cdnjs + fallback jsdelivr, mesma versão):
  a linha atual 1.x (1.4.0) é ESM/CJS com API quebrada
  (import { Chess } no lugar do global Chess()); migrar exige
  reescrever todos os pontos de uso no front — redesenho,
  não troca de URL. Mantido pinado + SRI + fallback; é lib
  pura de regras, sem rede e sem superfície de ataque própria.
- canvas-confetti 1.9.4 (jsdelivr): versão ATUAL mais recente
  (out/2025), mantida, zero dependências; uso só decorativo
  com disableForReducedMotion.
- Tailwind Play CDN (cdn.tailwindcss.com): sem versão nem SRI
  porque o script muda a cada acesso — item 500#57 separado,
  não confundir com este.

Proteção aplicada na Beta 288: SRI sha384 nas 4 libs que não
tinham integridade (chessboard CSS/JS, chess.js, confetti) via
scripts/aplicar_sri.py (content-type conferido, escrita
atômica); rodar o script de novo falha sem gravar nada se o
CDN trocar um arquivo — qualquer divergência vira investigação
manual, nunca aceite automático. Gate:
tests/test_beta288_cdn_review.py.
