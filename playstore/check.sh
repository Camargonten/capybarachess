#!/usr/bin/env bash
# Conferencias locais antes do build/envio. Nao envia nada.
set -euo pipefail
cd "$(dirname "$0")"
python3 - <<'PY'
import json, pathlib
t=json.loads(pathlib.Path("twa-manifest.json").read_text())
assert t["packageId"]=="br.com.capybarachess.app", t["packageId"]
assert t["host"]=="capybarachess.onrender.com", t["host"]
assert t["targetSdkVersion"]>=36, "target API precisa ser 36+"
assert "SEU-" not in json.dumps(t), "placeholder esquecido"
m=json.loads(pathlib.Path("../static/manifest.webmanifest").read_text())
assert "Beta" not in m["name"] and "Beta" not in m["short_name"]
assert m["orientation"]=="portrait" and m["categories"]==["games"]
for loc in ("pt-BR","en-US"):
    base=pathlib.Path("store-listing")/loc
    title=(base/"title.txt").read_text().strip()
    short=(base/"short-description.txt").read_text().strip()
    full=(base/"full-description.txt").read_text()
    assert len(title)<=30, (loc,len(title))
    assert len(short)<=80, (loc,len(short))
    assert len(full)<=4000, (loc,len(full))
    low=full.lower()
    assert "kids" not in low and "criança" not in low and "children" not in low
print("playstore: manifest, TWA e textos OK")
PY
grep -R --exclude=check.sh "SEU-APP\|SEU-DOMINIO" . && { echo "placeholder encontrado"; exit 1; } || true
echo "Lembrete manual: assetlinks no servidor, capturas reais, contas de revisao."
