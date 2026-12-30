#!/bin/sh
# Build NIRL Android client APK without Gradle (AGENTS.md convention):
# aapt2 link + javac + d8 + zipalign + apksigner, Temurin JDK 17.
# Env: JAVA_HOME, ANDROID_JAR, BUILD_TOOLS (dir containing aapt2/d8/zipalign/apksigner).
# Defaults match this lab VM layout; override on other machines. If the SDK is
# absent, fetch build-tools/platform zips directly from dl.google.com
# (sdkmanager breaks behind some proxies) and point the vars at them.
set -eu
cd "$(dirname "$0")"
JAVA_HOME="${JAVA_HOME:-$HOME/android-sdk/jdk-17.0.21+9}"
ANDROID_JAR="${ANDROID_JAR:-$HOME/android-sdk/platforms-tmp/android-35/android.jar}"
BUILD_TOOLS="${BUILD_TOOLS:-$HOME/android-sdk/build-tools-tmp/android-16}"
export JAVA_HOME
export PATH="$JAVA_HOME/bin:$PATH"
for p in "$JAVA_HOME/bin/javac" "$JAVA_HOME/bin/keytool" "$ANDROID_JAR" \
         "$BUILD_TOOLS/aapt2" "$BUILD_TOOLS/d8" "$BUILD_TOOLS/zipalign" \
         "$BUILD_TOOLS/apksigner"; do
  [ -e "$p" ] || { echo "missing: $p (set JAVA_HOME/ANDROID_JAR/BUILD_TOOLS)"; exit 1; }
done
mkdir -p build/classes build/dex
"$BUILD_TOOLS/aapt2" link -o build/unsigned.apk \
  -I "$ANDROID_JAR" --manifest app/src/main/AndroidManifest.xml \
  --min-sdk-version 26 --target-sdk-version 35
"$JAVA_HOME/bin/javac" -encoding UTF-8 -source 17 -target 17 -cp "$ANDROID_JAR" \
  -d build/classes app/src/main/java/org/nirl/client/*.java
"$BUILD_TOOLS/d8" --min-api 26 --lib "$ANDROID_JAR" \
  --output build/dex build/classes/org/nirl/client/*.class
cp build/unsigned.apk build/with-dex.apk
(cd build/dex && zip -q ../with-dex.apk classes.dex)
"$BUILD_TOOLS/zipalign" -f 4 build/with-dex.apk build/aligned.apk
if [ ! -f build/debug.keystore ]; then
  "$JAVA_HOME/bin/keytool" -genkeypair -keystore build/debug.keystore \
    -storepass android -keypass android -alias nirl-debug \
    -keyalg RSA -keysize 2048 -validity 3650 \
    -dname "CN=NIRL Debug,O=NIRL,C=VN" >/dev/null 2>&1
  echo "generated build/debug.keystore (debug only; never commit, never ship as release)"
fi
"$BUILD_TOOLS/apksigner" sign --ks build/debug.keystore \
  --ks-pass pass:android --key-pass pass:android \
  --out build/nirl-client.apk build/aligned.apk
"$BUILD_TOOLS/apksigner" verify --verbose build/nirl-client.apk
"$BUILD_TOOLS/aapt2" dump badging build/nirl-client.apk | head -n 5
ls -l build/nirl-client.apk
