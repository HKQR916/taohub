#!/usr/bin/env bash
set -euo pipefail
client_dir="$(cd "$(dirname "$0")" && pwd)"
mkdir -p "$client_dir/build/tests"
javac --release 11 -d "$client_dir/build/tests" \
    "$client_dir/src/com/taohub/client/UrlPolicy.java" "$client_dir/tests/UrlPolicyTest.java"
java -cp "$client_dir/build/tests" com.taohub.client.UrlPolicyTest
python3 "$client_dir/tests/check_manifest.py"

javac --release 11 -d "$client_dir/build/tests" \
    "$client_dir/src/com/taohub/client/TvState.java" "$client_dir/tests/TvStateTest.java"
java -cp "$client_dir/build/tests" com.taohub.client.TvStateTest

javac --release 11 -d "$client_dir/build/tests" \
    "$client_dir/src/com/taohub/client/NativeRing.java" \
    "$client_dir/src/com/taohub/client/NativeClock.java" \
    "$client_dir/src/com/taohub/client/NativeTsFilter.java" \
    "$client_dir/tests/NativeTransportTest.java"
java -cp "$client_dir/build/tests" com.taohub.client.NativeTransportTest
