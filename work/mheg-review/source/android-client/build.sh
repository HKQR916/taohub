#!/usr/bin/env bash
# Dependency-free Android CLI build. SDK and signing material stay outside source.
set -euo pipefail
client_dir="$(cd "$(dirname "$0")" && pwd)"
: "${ANDROID_SDK_ROOT:?Set ANDROID_SDK_ROOT to an Android SDK with platform 35 and build-tools 35.0.1}"
sdk_tools="${TAOHUB_BUILD_TOOLS_DIR:-$ANDROID_SDK_ROOT/build-tools/35.0.1}"
android_jar="$ANDROID_SDK_ROOT/platforms/android-35/android.jar"
build_dir="$client_dir/build"
for tool in aapt2 d8 zipalign apksigner; do
    test -x "$sdk_tools/$tool" || { echo "Missing Android build tool: $tool" >&2; exit 1; }
done
test -f "$android_jar" || { echo "Missing Android platform 35" >&2; exit 1; }
mkdir -p "$build_dir/gen" "$build_dir/classes" "$build_dir/dex"
# This is the disposable build directory owned by this script, never user data.
find "$build_dir/gen" "$build_dir/classes" "$build_dir/dex" -type f -delete
"$sdk_tools/aapt2" compile --dir "$client_dir/res" -o "$build_dir/resources.zip"
package_args=()
if [[ -n "${TAOHUB_APPLICATION_ID:-}" ]]; then package_args=(--rename-manifest-package "$TAOHUB_APPLICATION_ID"); fi
"$sdk_tools/aapt2" link -o "$build_dir/resources.apk" -I "${TAOHUB_RESOURCE_ANDROID_JAR:-$android_jar}" \
    "${package_args[@]}" --manifest "$client_dir/AndroidManifest.xml" --java "$build_dir/gen" \
    --min-sdk-version 26 --target-sdk-version 35 --version-code 7 --version-name 0.5.1 \
    -A "$client_dir/assets" "$build_dir/resources.zip"
find "$client_dir/src" "$build_dir/gen" -name '*.java' -print | while IFS= read -r source_file; do
    printf '"%s"\n' "$source_file"
done > "$build_dir/sources.args"
javac --release 11 -Xlint:deprecation -classpath "$android_jar" -d "$build_dir/classes" "@$build_dir/sources.args"
jar cf "$build_dir/classes.jar" -C "$build_dir/classes" .
"$sdk_tools/d8" --min-api 26 --lib "$android_jar" --output "$build_dir/dex" "$build_dir/classes.jar"
cp "$build_dir/resources.apk" "$build_dir/unaligned.apk"
(cd "$build_dir/dex" && zip -q -j "$build_dir/unaligned.apk" classes*.dex)
"$sdk_tools/zipalign" -f -p 4 "$build_dir/unaligned.apk" "$build_dir/taohub-unsigned.apk"
if [[ -n "${TAOHUB_KEYSTORE:-}" ]]; then
    : "${TAOHUB_KEYSTORE_PASS_FILE:?Set a private password-file path; do not put passwords in source}"
    "$sdk_tools/apksigner" sign --ks "$TAOHUB_KEYSTORE" --ks-key-alias "${TAOHUB_KEY_ALIAS:-taohub}" \
        --ks-pass "file:$TAOHUB_KEYSTORE_PASS_FILE" \
        --out "$build_dir/TaoHub-Android-0.5.1.apk" "$build_dir/taohub-unsigned.apk"
    "$sdk_tools/apksigner" verify --verbose "$build_dir/TaoHub-Android-0.5.1.apk"
    echo "Built: $build_dir/TaoHub-Android-0.5.1.apk"
else
    echo "Built unsigned APK: $build_dir/taohub-unsigned.apk"
    echo "Set TAOHUB_KEYSTORE and TAOHUB_KEYSTORE_PASS_FILE to make an installable signed APK."
fi
