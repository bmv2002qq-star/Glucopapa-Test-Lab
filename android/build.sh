#!/usr/bin/env bash
# Build isolated, disposable emulator-only preview; never installs to devices.
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
SDK="${ANDROID_SDK_ROOT:-${ANDROID_HOME:-}}"
[[ -n "$SDK" ]] || { echo 'Android SDK unavailable'; exit 3; }
BT="$SDK/build-tools/36.0.0"
JAR="$SDK/platforms/android-36/android.jar"
for tool in aapt2 d8 zipalign apksigner; do [[ -x "$BT/$tool" ]] || { echo "Missing $tool"; exit 3; }; done
[[ -f "$JAR" ]] || { echo 'Missing API36 platform'; exit 3; }
[[ ( $# -eq 1 || $# -eq 2 ) && ! -e "$1" ]] || { echo 'Usage: android/build.sh NEW_OUTPUT_DIR'; exit 2; }
mkdir -p "$1"; OUT="$(cd "$1" && pwd)"
WORK="$(mktemp -d)"; trap 'rm -rf -- "$WORK"' EXIT
mkdir -p "$WORK/classes" "$WORK/dex" "$WORK/assets"
cp "$ROOT/app/index.html" "$WORK/assets/index.html"
PIN=f1090064c36e1dc79420bbf5117a4576fa48b1a5
if [[ $# -eq 2 ]]; then
  V4="$(cd "$2" && pwd)"
  [[ "$(git -C "$V4" rev-parse HEAD)" == "$PIN" && -z "$(git -C "$V4" status --porcelain --untracked-files=all)" ]]
  printf "%s" "$PIN" > "$WORK/assets/v4-source.txt"
fi
(cd "$ROOT"; PYTHONDONTWRITEBYTECODE=1 python3 - "$WORK/assets" <<'PY'
import json,sys
from pathlib import Path
from runner.core import generate,parse_anchor,check_series
out=Path(sys.argv[1]);s=json.loads(Path("scenarios/S02.json").read_text(encoding="utf-8"));ref=json.loads(Path("reference/normal24.json").read_text(encoding="utf-8"));fixture=generate(s,parse_anchor("2026-01-01T00:00:00Z"))
assert all(x["status"]=="PASS" for x in check_series(fixture,ref))
(out/"fixture-s02.json").write_text(json.dumps(fixture),encoding="utf-8")
(out/"reference-s02.json").write_text(json.dumps(ref),encoding="utf-8")
PY
)
javac -encoding UTF-8 --release 8 -classpath "$JAR" -d "$WORK/classes" "$ROOT/android/src/org/glukopapa/testlab/MainActivity.java" "$ROOT/android/src/org/glukopapa/testlab/FixtureChecks.java" "$ROOT/android/src/org/glukopapa/testlab/CgmFixtureContract.java"
jar cf "$WORK/classes.jar" -C "$WORK/classes" .
"$BT/d8" --min-api 36 --lib "$JAR" --output "$WORK/dex" "$WORK/classes.jar"
"$BT/aapt2" link -I "$JAR" --manifest "$ROOT/android/AndroidManifest.xml" -A "$WORK/assets" -o "$WORK/unsigned.apk"
(cd "$WORK/dex"; zip -q "$WORK/unsigned.apk" classes.dex)
"$BT/zipalign" -p -f 4 "$WORK/unsigned.apk" "$WORK/aligned.apk"
# Temporary test key, deliberately not suitable for release/update distribution.
export LAB_KEY_PASS="$(python3 -c 'import secrets;print(secrets.token_hex(24))')"
keytool -genkeypair -alias lab -keyalg RSA -keysize 2048 -validity 2 -dname 'CN=Disposable GlucoPapa Test Lab' -storetype PKCS12 -keystore "$WORK/lab.p12" -storepass:env LAB_KEY_PASS
"$BT/apksigner" sign --ks "$WORK/lab.p12" --ks-key-alias lab --ks-pass env:LAB_KEY_PASS --out "$OUT/testlab-preview.apk" "$WORK/aligned.apk"
"$BT/apksigner" verify --verbose --print-certs "$OUT/testlab-preview.apk" > "$OUT/signature.txt"
if [[ $# -eq 2 ]]; then
  mkdir -p "$WORK/companion/classes" "$WORK/companion/dex"
  printf 'package org.glukopapa.v4.lite.cgm; final class BuildPin { static final String SOURCE="%s"; }\n' "$PIN" > "$WORK/companion/BuildPin.java"
  javac -encoding UTF-8 --release 17 -classpath "$JAR" -d "$WORK/companion/classes" "$ROOT/android/companion/FixtureActivity.java" "$WORK/companion/BuildPin.java" "$V4/core/cgm/src/main/java/org/glukopapa/v4/lite/cgm/"{CgmIntake,SgvJson,XdripSgvAdapter}.java
  jar cf "$WORK/companion/classes.jar" -C "$WORK/companion/classes" .
  "$BT/d8" --min-api 36 --lib "$JAR" --output "$WORK/companion/dex" "$WORK/companion/classes.jar"
  "$BT/aapt2" link -I "$JAR" --manifest "$ROOT/android/companion/AndroidManifest.xml" -o "$WORK/companion/unsigned.apk"
  (cd "$WORK/companion/dex"; zip -q "$WORK/companion/unsigned.apk" classes*.dex)
  "$BT/zipalign" -p -f 4 "$WORK/companion/unsigned.apk" "$WORK/companion/aligned.apk"
  "$BT/apksigner" sign --ks "$WORK/lab.p12" --ks-key-alias lab --ks-pass env:LAB_KEY_PASS --out "$OUT/v4-cgm-fixture.apk" "$WORK/companion/aligned.apk"
  "$BT/apksigner" verify --verbose --print-certs "$OUT/v4-cgm-fixture.apk" > "$OUT/companion-signature.txt"
  (cd "$OUT"; sha256sum testlab-preview.apk v4-cgm-fixture.apk > SHA256SUMS)
else
  (cd "$OUT"; sha256sum testlab-preview.apk > SHA256SUMS)
fi
