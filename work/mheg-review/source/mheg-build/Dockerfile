FROM python:3.12-slim-trixie
RUN apt-get update && apt-get install -y --no-install-recommends \
    build-essential cmake qt6-base-dev zlib1g-dev fonts-noto-cjk \
    && rm -rf /var/lib/apt/lists/*
WORKDIR /src
COPY . /src
RUN cmake -S . -B build -DCMAKE_BUILD_TYPE=Release && cmake --build build -j4
