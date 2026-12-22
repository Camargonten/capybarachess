# Play Store — pacote do Capybara Chess

- `twa-manifest.json`: Bubblewrap/TWA corrigido (domínio
  capybarachess.onrender.com, packageId br.com.capybarachess.app,
  targetSdk 36, retrato). Se o Bubblewrap remover `targetSdkVersion`
  ao regenerar, ajuste o `targetSdk` no projeto Android gerado e
  confira no AAB antes de enviar.
- `assetlinks.json.template`: modelo; o arquivo real é servido pelo
  jogo em `/.well-known/assetlinks.json` a partir de
  `ANDROID_PACKAGE_NAME` + `ANDROID_SHA256_CERT_FINGERPRINTS`.
- `build.sh` / `check.sh`: gerar AAB e conferir textos/manifests.
- `store-listing/pt-BR|en-US/`: título (≤30), curta (≤80), completa
  (≤4000). Sem anunciar Modo Kids nem compra com dinheiro real.
- `forms/`: respostas-base dos formulários do Play Console.
- `screenshots/`: instruções; capturas reais ainda pendentes.
- Guia completo e pendências do Gabriel: `../PLAYSTORE.md`.
