#!/usr/bin/env bash
# Gera o AAB (TWA/Bubblewrap). Rodar numa maquina com Node 18+ e JDK 17.
# A chave de upload NUNCA entra no repo/ZIP (ver .gitignore).
set -euo pipefail
cd "$(dirname "$0")"
command -v bubblewrap >/dev/null || { echo "Instale: npm i -g @bubblewrap/cli"; exit 1; }
./check.sh
mkdir -p android
cp twa-manifest.json android/
cd android
# init so na primeira vez (cria o projeto Android a partir do manifest web)
[ -f build.gradle ] || bubblewrap init --manifest=https://capybarachess.onrender.com/static/manifest.webmanifest
bubblewrap update
bubblewrap build
echo "AAB gerado. Confira targetSdk 36 no projeto e guarde a keystore com backup."
