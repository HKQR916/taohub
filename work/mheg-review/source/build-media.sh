#!/bin/sh
# Linux container build; sources and hashes are pinned for reproducibility.
set -eu
case "${ENABLE_AVS_PLUS:-0}" in
    0|1) ;;
    *) echo 'ENABLE_AVS_PLUS must be 0 or 1' >&2; exit 1 ;;
esac
case "${ENABLE_AVS2:-0}" in
    0|1) ;;
    *) echo 'ENABLE_AVS2 must be 0 or 1' >&2; exit 1 ;;
esac
mkdir -p /build /opt/harbour-media/share/licenses
cd /build
avs2_option=
if [ "${ENABLE_AVS2:-0}" = 1 ]; then
    curl --fail --location --retry 3 --retry-all-errors https://codeload.github.com/xatabhk/davs2-10bit/tar.gz/21d64c8f8e36af71fc7a488cd6f789c86cdd1200 -o davs2.tar.gz
    echo 'b048fb17c976d4733b6ac21114db648f16c906e1f9fd67de639b4fe80c518d25  davs2.tar.gz' | sha256sum -c -
    tar -xzf davs2.tar.gz
    echo '744c89750ea9732eaaed121857ae29b3c68720fc6b85c2b50cb5dd37840ad5a4  /patches/davs2-linux-10bit.patch' | sha256sum -c -
    (cd davs2-10bit-21d64c8f8e36af71fc7a488cd6f789c86cdd1200 && \
        patch --batch --fuzz=0 -p1 < /patches/davs2-linux-10bit.patch)
    (cd davs2-10bit-21d64c8f8e36af71fc7a488cd6f789c86cdd1200/build/linux && \
        ./configure --prefix=/opt/harbour-media --enable-pic --disable-cli --bit-depth=10 --disable-asm && \
        make -j4 && make install)
    cp davs2-10bit-21d64c8f8e36af71fc7a488cd6f789c86cdd1200/COPYING /opt/harbour-media/share/licenses/davs2-COPYING
    cp davs2.tar.gz /patches/avs2-SOURCE.json /patches/davs2-linux-10bit.patch /opt/harbour-media/share/licenses/
    avs2_option=--enable-libdavs2
fi
curl --fail --location --retry 3 https://github.com/xqq/libaribcaption/archive/refs/tags/v1.1.2.tar.gz -o caption.tar.gz
echo '649b50bde99272b97c66af2a8400163e2f84eae072d252daa26baaaf0866a1c2  caption.tar.gz' | sha256sum -c -
tar -xzf caption.tar.gz
cmake -S libaribcaption-1.1.2 -B caption-build \
    -DCMAKE_BUILD_TYPE=Release -DCMAKE_POSITION_INDEPENDENT_CODE=ON \
    -DCMAKE_INSTALL_PREFIX=/opt/harbour-media -DCMAKE_INSTALL_LIBDIR=lib \
    -DARIBCC_SHARED_LIBRARY=OFF -DARIBCC_BUILD_TESTS=OFF
cmake --build caption-build --parallel 4
cmake --install caption-build
cp libaribcaption-1.1.2/LICENSE /opt/harbour-media/share/licenses/libaribcaption-LICENSE
curl --fail --location --retry 3 https://ffmpeg.org/releases/ffmpeg-7.1.5.tar.xz -o ffmpeg.tar.xz
echo 'de668509caf9e35e3cd162473441fdb29538c6d96ed080292b3cf9e6fc5d558f  ffmpeg.tar.xz' | sha256sum -c -
tar -xJf ffmpeg.tar.xz
cd ffmpeg-7.1.5
patch --batch --fuzz=0 -p1 < /patches/ffmpeg-arib-clear.patch
if [ "${ENABLE_AVS_PLUS:-0}" = 1 ]; then
    echo '7607a2a43bf2c0dff76e1452a9cfaf8a6bb1b96f2b1105f06e6ab73eae384b5e  /patches/ffmpeg-avs-plus.patch' | sha256sum -c -
    patch --batch --fuzz=0 -p1 < /patches/ffmpeg-avs-plus.patch
    cp /patches/ffmpeg-avs-plus.patch /patches/avs-plus-SOURCE.json /opt/harbour-media/share/licenses/
fi
case "${ENABLE_VAAPI:-1}" in
    0) vaapi_option=--disable-vaapi ;;
    1) vaapi_option=--enable-vaapi ;;
    *) echo 'ENABLE_VAAPI must be 0 or 1' >&2; exit 1 ;;
esac
PKG_CONFIG_PATH=/opt/harbour-media/lib/pkgconfig ./configure \
    --prefix=/opt/harbour-media --disable-autodetect --disable-doc \
    --extra-version=taohub-arib-clear-2 \
    --disable-debug --disable-ffplay --disable-avdevice \
    --enable-gpl --enable-libx264 --enable-libx265 --enable-libaribcaption "$vaapi_option" $avs2_option
make -j4
make install
cp COPYING.GPLv2 COPYING.GPLv3 /opt/harbour-media/share/licenses/
cp /patches/ffmpeg-arib-clear.patch /opt/harbour-media/share/licenses/
# Fail the image build if bitmap ARIB support was not actually compiled.
/opt/harbour-media/bin/ffmpeg -hide_banner -decoders 2>/dev/null | grep -q ' libaribcaption '

# AVS+ is an explicit build choice; ordinary images retain the stock decoder.
if [ "${ENABLE_AVS_PLUS:-0}" = 1 ]; then
    /opt/harbour-media/bin/ffmpeg -hide_banner -decoders 2>/dev/null | grep ' cavs ' | grep -q 'AVS1-P16, Guangdian'
fi
if [ "${ENABLE_AVS2:-0}" = 1 ]; then
    /opt/harbour-media/bin/ffmpeg -hide_banner -decoders 2>/dev/null | grep -q ' libdavs2 '
fi
