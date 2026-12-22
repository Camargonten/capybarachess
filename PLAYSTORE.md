# Capybara Chess na Google Play Store

App Android via **Trusted Web Activity (TWA/Bubblewrap)**: abre
https://capybarachess.onrender.com em tela cheia, sem reescrever o
jogo. Pacote: `br.com.capybarachess.app` (não muda depois de publicar).

## Já pronto no repo

| Item | Onde |
|---|---|
| Manifest PWA (nome sem Beta, retrato, categoria games, ícones any+maskable) | `static/manifest.webmanifest` |
| TWA corrigido (domínio real, targetSdk 36) | `playstore/twa-manifest.json` |
| Asset Links (modelo + rota servida por variáveis) | `playstore/assetlinks.json.template`, `/.well-known/assetlinks.json` |
| Build/conferência | `playstore/build.sh`, `playstore/check.sh` |
| Ficha pt-BR e en-US (sem Kids, sem compra real) | `playstore/store-listing/` |
| Formulários-base | `playstore/forms/` (dados, classificação, público 13+, acesso, teste fechado) |
| Ícone 512 + feature graphic 1024×500 | `static/store/` |
| Licenças/créditos | `LICENSE`, `NOTICE.md`, `licenses/` |

Sem anúncios, sem compra com dinheiro real, sem permissões especiais.

## Requisitos técnicos do envio

- **Formato AAB** (não APK) para produção.
- **Target API 36** (Android 16): conferir no projeto gerado pelo
  Bubblewrap e no AAB; se a ferramenta gerar menor, atualizar
  Bubblewrap/Android Gradle Plugin até mirar 36 antes de enviar.
- Play App Signing ligado; SHA-256 da assinatura da Play (e, se
  quiser, o da chave de upload) em
  `ANDROID_SHA256_CERT_FINGERPRINTS`, com
  `ANDROID_PACKAGE_NAME=br.com.capybarachess.app` no servidor.
  Conferir `https://capybarachess.onrender.com/.well-known/assetlinks.json`
  — sem isso o app abre com barra do Chrome.
- Política de privacidade e exclusão de conta públicas:
  `/privacidade` e `/excluir-conta`; exclusão também dentro do app.
- Login Google com callback de produção publicado no Google Cloud.

## Pendências do Gabriel (só ele faz)

1. **Conta de desenvolvedor Play: taxa única de US$ 25** + verificação
   de identidade.
2. **Chave de upload** (`.keystore`) gerada no build: guardar com
   backup fora do repo; perder a chave = não atualizar o app.
3. **Contas de revisão** (usuário comum + responsável p/ fluxo Kids),
   sem privilégio de admin — ver `playstore/forms/app-access.md`.
4. **Capturas reais** de celular — ver `playstore/screenshots/README.md`.
5. **Servidor sempre ligado** durante teste fechado e revisão (plano
   free que dorme causa timeout/rejeição); decidir plano pago ou
   aceitar o risco conscientemente.
6. **Teste fechado: 12 testadores por 14 dias** (conta pessoal nova;
   conferir regra vigente no Console) antes de pedir produção.
7. Recrutar testadores, responder formulários conferindo contra o app
   final, e validar juridicamente público 13+ x Modo Kids
   (ressalva Families em `playstore/forms/target-audience.md`).

## Ordem sugerida

1. Servidor estável + assetlinks conferido. 2. `./playstore/check.sh`
e `build.sh` geram o AAB. 3. Conta Play + app + Play App Signing.
4. Ficha, formulários, capturas, contas de revisão. 5. Teste fechado
12×14. 6. Pedir produção; monitorar crashes/ANR e avaliações.

Compra real futura exige Google Play Billing para bem digital no app
e todo o checklist de `docs/VENDA_E_PAGAMENTOS.md` — não ligar por
atalho fora da Play.
