#!/bin/sh
# Build adapter with a recorded opt-in screen export; Rust remains locked.
set -eu
prefix=/opt/taohub-cc
work=/tmp/taohub-cc-build
mkdir -p "$work" "$prefix/bin" "$prefix/lib" "$prefix/share/source"
cd "$work"
fetch() {
    name=$1; url=$2; hash=$3
    if [ -n "${CC_ARCHIVE_CACHE:-}" ] && [ -f "$CC_ARCHIVE_CACHE/$name" ]; then
        cp "$CC_ARCHIVE_CACHE/$name" "$name"
    else
        curl -fL --retry 3 --connect-timeout 15 --max-time 300 "$url" -o "$name"
    fi
    echo "$hash  $name" | sha256sum -c -
    cp "$name" "$prefix/share/source/"
    tar -xzf "$name"
}
fetch ccextractor-v0.96.6.tar.gz https://codeload.github.com/CCExtractor/ccextractor/tar.gz/refs/tags/v0.96.6 d2bda9d2071ccf7a81a43c10e82ec00899b2a25b391c300e965274f92ad46208
fetch gpac-v2.4.0.tar.gz https://codeload.github.com/gpac/gpac/tar.gz/refs/tags/v2.4.0 99c8c994d5364b963d18eff24af2576b38d38b3460df27d451248982ea16157a
fetch corrosion-v0.5.1.tar.gz https://codeload.github.com/corrosion-rs/corrosion/tar.gz/refs/tags/v0.5.1 843334a9f0f5efbc225dccfa88031fe0f2ec6fd787ca1e7d55ed27b2c25d9c97
cd gpac-2.4.0
./configure --prefix="$prefix" --disable-x11 --use-ssl=no --use-zlib=system
make -j2 lib
make install-lib
cd "$work"
export PKG_CONFIG_PATH="$prefix/lib/pkgconfig"
export LD_LIBRARY_PATH="$prefix/lib"
export LIBRARY_PATH="$prefix/lib"
manifest="$work/ccextractor-0.96.6/src/rust/Cargo.toml"
echo "95c09df178b478cf3268ced59f43420cf0d3c32c7e2336653b746c29b7d3715e  ccextractor-0.96.6/src/rust/Cargo.lock" | sha256sum -c -
(cd "$work/ccextractor-0.96.6" && patch -p1 < /cc-build/taohub-screen.patch)
cargo fetch --locked --manifest-path "$manifest"
cmake -S ccextractor-0.96.6/src -B build -DCMAKE_BUILD_TYPE=Release \
    -DWITH_OCR=OFF -DWITH_HARDSUBX=OFF -DWITH_FFMPEG=OFF \
    -DFETCHCONTENT_SOURCE_DIR_CORROSION="$work/corrosion-0.5.1"
CARGO_NET_OFFLINE=true cmake --build build -j2
install -m 755 build/ccextractor "$prefix/bin/ccextractor"
"$prefix/bin/ccextractor" --version
# Keep complete matching source and transitive Rust source/license notices.
cargo vendor --locked --versioned-dirs --manifest-path "$manifest" "$prefix/share/source/rust-vendor" > "$prefix/share/source/cargo-vendor-config.txt"
cp ccextractor-0.96.6/src/rust/Cargo.lock "$prefix/share/source/"
cp /cc-build/SOURCE.json /cc-build/taohub-screen.patch /cc-build/build.sh "$prefix/share/source/"
cp ccextractor-0.96.6/LICENSE.txt "$prefix/share/source/CCExtractor-LICENSE.txt"
cp gpac-2.4.0/COPYING "$prefix/share/source/GPAC-COPYING"
