#!/usr/bin/env bash
# New Synology installation only; no APT, service-manager changes or data deletion.
set -Eeuo pipefail
ROOT=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd -P)
source "$ROOT/install.sh"
export PATH="$PATH:/var/packages/ContainerManager/target/usr/bin:/var/packages/Docker/target/usr/bin:/usr/local/bin"
is_synology() { [[ -f /etc.defaults/VERSION && -f /etc/synoinfo.conf ]]; }
port_busy() { local hex; printf -v hex '%04X' "$1"; awk -v p=":$hex" '$4=="0A" && substr($2,length($2)-4)==p {found=1} END {exit !found}' /proc/net/tcp /proc/net/tcp6; }
synology_usage() {
 cat <<'HELP'
Usage: sudo bash install-synology.sh [options]
  --intel / --cpu       Default: auto-detect an exposed Intel GPU, otherwise CPU
  --device PATH         Intel render device (e.g. /dev/dri/renderD128)
  --avs-plus            Include the bundled AVS+ decoder (not AVS2/AVS3/DRA)
  --port NUMBER         HTTP port, default 8787
  --bind IPv4           Listen address, default 0.0.0.0
  --project NAME        Separate Compose project, default taohub-synology
  --image NAME          Use an already loaded local image instead of building
  --no-tailscale-https  Skip optional automatic Tailscale HTTPS detection
  --check               Read-only prerequisites/device/port check
  -h / --help           Show help
Install Container Manager (or Docker) in DSM Package Center first.
First source build downloads dependencies and compiles media tools.
This script refuses existing projects/configs and occupied ports. Existing NAS
installations must retain their original Compose files, overlays and data.
HELP
}
synology_main() {
 TAILSCALE_HTTPS=auto; MODE=auto DEVICE= SELECTED_GID= PORT=8787 BIND=0.0.0.0 PROJECT=taohub-synology AVS=0 CHECK=0 IMAGE=
 while (($#)); do
  case "$1" in
   --no-tailscale-https) TAILSCALE_HTTPS=off;shift;;
   --intel) MODE=intel;shift;; --cpu) MODE=cpu;shift;; --avs-plus) AVS=1;shift;; --check) CHECK=1;shift;;
   --device|--port|--bind|--project|--image) (($#>=2)) || die "$1 needs a value"; case "$1" in --device) DEVICE=$2;; --port) PORT=$2;; --bind) BIND=$2;; --project) PROJECT=$2;; --image) IMAGE=$2;; esac;shift 2;;
   -h|--help) synology_usage;return;; *) die "Unknown option: $1";;
  esac
 done
 [[ $(platform) == Linux ]] && is_synology || die 'Run this script on Synology DSM.'
 case "$(machine)" in x86_64|aarch64|arm64) :;; *) die 'This source installer supports x86_64 / ARM64 NAS only.';; esac
 [[ "$PORT" =~ ^[0-9]{1,5}$ ]] && ((10#$PORT>=1 && 10#$PORT<=65535)) || die 'Invalid port.';PORT=$((10#$PORT))
 [[ "$PROJECT" =~ ^[a-z0-9][a-z0-9_-]{0,47}$ ]] || die 'Invalid project name.'
 [[ "$BIND" =~ ^([0-9]{1,3}\.){3}[0-9]{1,3}$ ]] || die 'Use an IPv4 listen address.'
 local octet;for octet in ${BIND//./ };do ((10#$octet<=255)) || die 'Invalid IPv4 address.';done
 [[ -z "$IMAGE" || "$IMAGE" =~ ^[a-zA-Z0-9][a-zA-Z0-9._:/@-]*$ ]] || die 'Invalid local image name.'
 cd -- "$ROOT"
 select_mode
 command -v docker >/dev/null || die 'Install Container Manager / Docker through DSM Package Center.'
 local endpoint=${DOCKER_HOST:-}
 [[ -n "$endpoint" ]] || endpoint=$(docker context inspect --format '{{(index .Endpoints "docker").Host}}')
 [[ "$endpoint" == unix://* ]] || die 'Select the local NAS Docker context, not a remote daemon.'
 docker info >/dev/null 2>&1 || die 'Docker is unavailable. Start Container Manager and run this command with sudo.'
 if docker compose version >/dev/null 2>&1;then COMPOSE=(docker compose);elif command -v docker-compose >/dev/null && docker-compose version >/dev/null 2>&1;then COMPOSE=(docker-compose);else die 'Docker Compose is missing from the DSM Docker package.';fi
 port_busy "$PORT" && die "Port $PORT is occupied; choose --port with a free port."
 [[ -z $(docker ps -aq --filter "label=com.docker.compose.project=$PROJECT") ]] || die 'This project already exists. Keep its existing Compose files and data when upgrading.'
 [[ ! -e compose.synology.yaml && ! -L compose.synology.yaml ]] || die 'compose.synology.yaml already exists; it will not be overwritten.'
 [[ ! -L .env ]] || die '.env must not be a symlink.'
 [[ -z "$IMAGE" ]] || docker image inspect "$IMAGE" >/dev/null 2>&1 || die 'Load the requested local image first.'
 if ((CHECK));then log "Synology preflight passed: $SELECTED_MODE, port $PORT, project $PROJECT. No files changed.";return;fi
 is_root || die 'Run with sudo bash install-synology.sh (no DSM packages are installed automatically).'
 local file;for file in .env.example Dockerfile Dockerfile.cpu build-media.sh server.py tvh_profiles.py font_settings.py web/index.html;do [[ -f "$file" ]] || die "Missing $file; extract the complete archive.";done
 umask 077
 if [[ ! -e .env ]];then cp .env.example .env;chmod 600 .env;fi
 [[ -f .env ]] || die '.env must be a regular file.'
 local dockerfile=Dockerfile.cpu encoder=cpu
 if [[ "$SELECTED_MODE" == intel ]];then dockerfile=Dockerfile;encoder=vaapi;fi
 if [[ -z "$IMAGE" ]];then IMAGE="taohub-synology-v0327:$PROJECT";docker build -f "$dockerfile" --build-arg "ENABLE_AVS_PLUS=$AVS" -t "$IMAGE" .;fi
 # The generated file is private; credential values remain in .env / the data volume.
 (set -o noclobber; cat > compose.synology.yaml <<EOF
services:
  harbour-tv:
    image: "$IMAGE"
    restart: unless-stopped
    network_mode: host
    env_file: .env
    environment:
      HOST: "$BIND"
      PORT: "$PORT"
      ENCODER: "$encoder"
      VAAPI_DEVICE: "${SELECTED_DEVICE:-/dev/dri/renderD128}"
      CPU_PRESET: ultrafast
      DATA_DIR: /data
      PYTHONDONTWRITEBYTECODE: "1"
    volumes:
      - taohub-data:/data
    read_only: true
    tmpfs:
      - /tmp:uid=10001,gid=10001,mode=1777,size=384m
    security_opt:
      - no-new-privileges:true
    cap_drop:
      - ALL
    stop_grace_period: 10s
EOF
 if [[ "$SELECTED_MODE" == intel ]];then cat >> compose.synology.yaml <<EOF
    devices:
      - "$SELECTED_DEVICE:$SELECTED_DEVICE"
    group_add:
      - "$SELECTED_GID"
EOF
 fi
 printf '\nvolumes:\n  taohub-data:\n' >> compose.synology.yaml
 )
 tailscale_https_prepare "$PORT"
 COMPOSE+=(-p "$PROJECT" -f compose.synology.yaml)
 if ((HTTPS_OVERLAY));then COMPOSE+=(-f "$ROOT/compose.tailscale.yaml");fi
 "${COMPOSE[@]}" config --quiet
 "${COMPOSE[@]}" up -d --no-build
 "${COMPOSE[@]}" ps
 tailscale_https_enable "$PORT"
 log "Started: http://<NAS-IP>:$PORT . Save compose.synology.yaml and keep volume ${PROJECT}_taohub-data."
 log 'Set Tvheadend in Connection settings and create an administrator before exposing this service.'
}
if [[ ${BASH_SOURCE[0]} == "$0" ]];then synology_main "$@";fi
