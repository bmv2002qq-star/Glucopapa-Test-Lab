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
[[ $# -eq 1 && ! -e "$1" ]] || { echo 'Usage: android/build.sh NEW_OUTPUT_DIR'; exit 2; }
mkdir -p "$1"; OUT="$(cd "$1" && pwd)"
WORK="$(mktemp -d)"; trap 'rm -rf -- "$WORK"' EXIT
mkdir -p "$WORK/classes" "$WORK/dex" "$WORK/assets"
cp "$ROOT/app/index.html" "$WORK/assets/index.html"
javac -encoding UTF-8 --release 8 -classpath "$JAR" -d "$WORK/classes" "$ROOT/android/src/org/glukopapa/testlab/MainActivity.java"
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
(cd "$OUT"; sha256sum testlab-preview.apk > SHA256SUMS)
