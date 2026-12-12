#!/bin/sh
# Builds WoofQuest.apk without Gradle.
# Needs: JDK 17+, Android build-tools 36.1 and platform 36 (set BT and PLATFORM), python3.
# Signing key: set KEYSTORE (and KS_PASS); a key made once must be reused, or phones will refuse the update.
set -e
cd "$(dirname "$0")"
BT=${BT:-/opt/android/android-16}
PLATFORM=${PLATFORM:-/opt/android/android-36/android.jar}
KEYSTORE=${KEYSTORE:-$HOME/woofquest.jks}
KS_PASS=${KS_PASS:-woofquest}
VERSION_CODE=${VERSION_CODE:-1}
VERSION_NAME=${VERSION_NAME:-1.0}
python3 ../web/build.py
rm -rf build && mkdir -p build/classes build/dex
"$BT/aapt2" compile --dir app/res -o build/res.zip
"$BT/aapt2" link -o build/base.apk -I "$PLATFORM" --manifest app/AndroidManifest.xml -A app/assets \
  --min-sdk-version 24 --target-sdk-version 36 --version-code "$VERSION_CODE" --version-name "$VERSION_NAME" \
  -0 html build/res.zip
javac --release 17 -nowarn -classpath "$PLATFORM" -d build/classes $(find app/src -name '*.java')
"$BT/d8" --release --min-api 24 --lib "$PLATFORM" --output build/dex $(find build/classes -name '*.class')
cp build/base.apk build/unaligned.apk
(cd build/dex && zip -q -X ../unaligned.apk classes.dex)
"$BT/zipalign" -f -p 4 build/unaligned.apk build/aligned.apk
if [ ! -f "$KEYSTORE" ]; then
  keytool -genkeypair -keystore "$KEYSTORE" -storepass "$KS_PASS" -keypass "$KS_PASS" -alias woofquest \
    -keyalg RSA -keysize 2048 -validity 10000 -dname "CN=Woof Quest" >/dev/null 2>&1
fi
"$BT/apksigner" sign --ks "$KEYSTORE" --ks-pass "pass:$KS_PASS" --out build/WoofQuest.apk build/aligned.apk
"$BT/apksigner" verify --print-certs build/WoofQuest.apk | head -2
ls -la build/WoofQuest.apk
