FROM node:22-bookworm-slim AS bml-runtime
FROM python:3.12-slim-trixie AS mheg-build
RUN apt-get update && apt-get install -y --no-install-recommends build-essential cmake qt6-base-dev zlib1g-dev \
    && rm -rf /var/lib/apt/lists/*
COPY mheg-build /mheg
RUN cmake -S /mheg -B /mheg/build -DCMAKE_BUILD_TYPE=Release -DCMAKE_INSTALL_PREFIX=/opt/taohub-mheg \
    && cmake --build /mheg/build -j4 && cmake --install /mheg/build

FROM python:3.12-slim-trixie AS media-build
ARG ENABLE_AVS_PLUS=0
RUN apt-get update && apt-get install -y --no-install-recommends \
    build-essential cmake pkg-config nasm curl ca-certificates xz-utils patch \
    libfreetype-dev libfontconfig-dev libx264-dev libx265-dev libva-dev \
    && rm -rf /var/lib/apt/lists/*
COPY build-media.sh /build-media.sh
COPY patches /patches
RUN ENABLE_AVS_PLUS=$ENABLE_AVS_PLUS sh /build-media.sh

FROM rust:1.90-slim-trixie AS cc-build
RUN apt-get update && apt-get install -y --no-install-recommends build-essential cmake pkg-config libclang-19-dev zlib1g-dev libpng-dev libfreetype-dev ca-certificates git curl \
    && rm -rf /var/lib/apt/lists/*
COPY cc-build /cc-build
RUN sh /cc-build/build.sh

FROM python:3.12-slim-trixie
RUN sed -i 's/Components: main$/Components: main contrib non-free non-free-firmware/' /etc/apt/sources.list.d/debian.sources \
    && apt-get update && apt-get install -y --no-install-recommends \
    ffmpeg vainfo intel-media-va-driver-non-free i965-va-driver-shaders ca-certificates \
    fontconfig libfontconfig1 libfreetype6 libstdc++6 fonts-noto-cjk libqt6gui6 qt6-qpa-plugins \
    && fc-cache -f \
    && rm -rf /var/lib/apt/lists/* \
    && useradd --uid 10001 --create-home harbour \
    && mkdir /data && chown 10001:10001 /data
WORKDIR /app
COPY requirements.txt /app/requirements.txt
RUN pip install --no-cache-dir -r /app/requirements.txt
COPY --from=media-build /opt/harbour-media/bin/ /usr/local/bin/
COPY --from=media-build /opt/harbour-media/share/licenses/ /usr/local/share/licenses/harbour-media/
COPY --from=bml-runtime /usr/local/bin/node /usr/local/bin/node
COPY --from=mheg-build /opt/taohub-mheg/bin/taohub-mheg /usr/local/bin/taohub-mheg
COPY mheg-build /usr/local/share/taohub-mheg-source
COPY --from=cc-build /opt/taohub-cc/bin/ /usr/local/bin/
COPY --from=cc-build /opt/taohub-cc/lib/libgpac.so* /usr/local/lib/
COPY --from=cc-build /opt/taohub-cc/share/source/ /usr/local/share/taohub-cc-source/
RUN ldconfig && ccextractor --version
COPY server.py native_decode.py tvh_profiles.py tvh_status.py anthem_guard.py build_anthem_fp.py anthem_fp.npz font_settings.py timezone_settings.py receiver_storage.py tv_settings.py bml_network.py atsc.py access.py epg.py zh_search.py translation.py benchmark.py datacast.py mheg5.py hls_captions.py recordings.py logos.py bml-decoder.cjs /app/
COPY licenses /app/licenses
COPY web /app/web
USER 10001:10001
ENV PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1 DATA_DIR=/data
EXPOSE 8787
CMD ["python", "server.py"]
