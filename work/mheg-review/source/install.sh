#!/usr/bin/env bash
# TaoHub host bootstrap. Run from the extracted application: sudo bash install.sh
set -Eeuo pipefail

TAOHUB_ROOT=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd -P)

log() { printf '[TaoHub] %s\n' "$*"; }
die() { printf '[TaoHub] ERROR: %s\n' "$*" >&2; exit 1; }
usage() {
    cat <<'HELP'
Usage: sudo bash install.sh [options]
  --mode auto|intel|cpu  Select processing (default: auto-detect Intel, else CPU)
  --intel / --cpu       Shortcuts for --mode intel / --mode cpu
  --device PATH         Select an Intel /dev/dri/renderD* device
  --prepare-only        Install prerequisites and create .env; do not build/start TaoHub
  --check               Read-only preflight; does not install, start services or write files
  --skip-packages       Require existing Docker, Compose, Buildx and Python 3
  --no-tailscale-https  Skip optional automatic Tailscale HTTPS detection
  --https               Also use compose.https.yaml and existing TLS path settings
  --system-ffmpeg       Use the existing x86_64 host FFmpeg/FFprobe overlay
  --arib-fallback       Keep host AVS+/DRA; build bundled ARIB subtitle tools too
  --avs-plus            Build the bundled AVS+ decoder while retaining ARIB
  -h / --help           Show this help

Automatic package installation supports Ubuntu 22.04+ with APT. Existing complete
Docker installations on other Linux distributions can use --skip-packages.
Run again to update/rebuild. Existing application data volumes are retained.
HELP
}

# Small wrappers also allow the installer to be tested without root or real devices.
platform() { uname -s; }
machine() { uname -m; }
is_root() { [[ $(id -u) == 0 ]]; }
elevate() { exec sudo bash "$TAOHUB_ROOT/install.sh" "$@"; }
os_id() { ( . /etc/os-release; printf '%s' "${ID:-unknown}" ); }
render_nodes() {
    local node
    for node in /dev/dri/renderD*; do [[ -c "$node" ]] && printf '%s\n' "$node"; done
    return 0
}
is_render_device() { [[ "$1" =~ ^/dev/dri/renderD[0-9]+$ && -c "$1" ]]; }
intel_vendor() {
    local vendor
    vendor=$(cat "/sys/class/drm/${1##*/}/device/vendor" 2>/dev/null) || return 1
    [[ "$vendor" == 0x8086 ]]
}
render_gid() { stat -c '%g' "$1"; }
system_ffmpeg_ready() {
    [[ -x /usr/local/bin/ffmpeg && -x /usr/local/bin/ffprobe &&
       -r /usr/lib/x86_64-linux-gnu/ld-linux-x86-64.so.2 && -d /usr/local/lib ]]
}

select_mode() {
    local node
    SELECTED_DEVICE=
    if [[ "$MODE" == cpu ]]; then
        [[ -z "$DEVICE" ]] || die '--device cannot be used with CPU mode.'
        SELECTED_MODE=cpu
        return
    fi
    if [[ -n "$DEVICE" ]]; then
        is_render_device "$DEVICE" || die "Not a DRM render character device: $DEVICE"
        intel_vendor "$DEVICE" || die "Cannot confirm an Intel GPU at $DEVICE. Use --cpu for software encoding."
        SELECTED_DEVICE=$DEVICE
    else
        while IFS= read -r node; do
            if intel_vendor "$node"; then SELECTED_DEVICE=$node; break; fi
        done < <(render_nodes)
    fi
    if [[ -n "$SELECTED_DEVICE" ]]; then
        SELECTED_MODE=intel
        SELECTED_GID=$(render_gid "$SELECTED_DEVICE")
        [[ "$SELECTED_GID" =~ ^[0-9]+$ ]] || die 'The render group ID is not numeric.'
    elif [[ "$MODE" == intel ]]; then
        die 'No Intel DRM render device was found. Check GPU passthrough/drivers, or use --cpu.'
    else
        SELECTED_MODE=cpu
    fi
}

apt_candidate() {
    local candidate
    candidate=$(LC_ALL=C apt-cache policy "$1" | awk '/Candidate:/ {print $2; exit}')
    [[ -n "$candidate" && "$candidate" != '(none)' ]]
}
package_installed() {
    [[ $(dpkg-query -W -f='${Status}' "$1" 2>/dev/null || true) == 'install ok installed' ]]
}
install_prerequisites() {
    local needs=() item family=ubuntu missing=0
    if package_installed docker-ce-cli || package_installed docker-ce; then family=ce; fi
    if ! command -v docker >/dev/null 2>&1; then
        if [[ "$family" == ce ]]; then needs+=(docker-ce-cli); else needs+=(docker.io); fi
    fi
    if ! docker compose version >/dev/null 2>&1; then
        if [[ "$family" == ce ]]; then needs+=(docker-compose-plugin); else needs+=(docker-compose-v2); fi
    fi
    if ! docker buildx version >/dev/null 2>&1; then
        if [[ "$family" == ce ]]; then needs+=(docker-buildx-plugin); else needs+=(docker-buildx); fi
    fi
    command -v python3 >/dev/null 2>&1 || needs+=(python3)
    ((${#needs[@]})) || return 0
    [[ "$SKIP_PACKAGES" == 0 ]] || die "Missing prerequisites: ${needs[*]}. Install them first, then retry."
    [[ $(os_id) == ubuntu ]] && command -v apt-get >/dev/null 2>&1 || die 'Automatic packages require Ubuntu. Install Docker/Compose/Buildx/Python 3, then use --skip-packages.'
    log "Installing required packages: ${needs[*]}"
    apt-get update
    for item in "${needs[@]}"; do apt_candidate "$item" || missing=1; done
    if ((missing)) && [[ "$family" == ubuntu ]]; then
        log 'Required Ubuntu packages are unavailable; enabling the Ubuntu universe component.'
        if ! command -v add-apt-repository >/dev/null 2>&1; then
            apt-get install -y --no-install-recommends --no-remove software-properties-common
        fi
        add-apt-repository -y universe
        apt-get update
    fi
    for item in "${needs[@]}"; do
        apt_candidate "$item" || die "No APT candidate for $item. Check your Ubuntu repositories (or restore the Docker APT repository for existing Docker CE)."
    done
    # Refuse removals rather than replacing an existing Docker installation.
    apt-get install -y --no-install-recommends --no-remove "${needs[@]}"
    docker compose version >/dev/null 2>&1 || die 'Compose is still unavailable after package installation.'
    docker buildx version >/dev/null 2>&1 || die 'Buildx is still unavailable after package installation.'
}

ensure_daemon() {
    local endpoint=${DOCKER_HOST:-}
    if [[ -n ${DOCKER_CONTEXT:-} ]]; then
        endpoint=$(docker context inspect --format '{{(index .Endpoints "docker").Host}}' "$DOCKER_CONTEXT") || die 'Cannot inspect the selected Docker context.'
    elif [[ -z "$endpoint" ]]; then
        endpoint=$(docker context inspect --format '{{(index .Endpoints "docker").Host}}') || die 'Cannot inspect the local Docker context.'
    fi
    [[ "$endpoint" == unix://* ]] || die 'This installer targets the local Linux host. Select a local Docker context instead of a remote daemon.'
    if docker info >/dev/null 2>&1; then return; fi
    log 'Starting the local Docker service.'
    if command -v systemctl >/dev/null 2>&1 && systemctl enable --now docker; then :
    elif command -v service >/dev/null 2>&1 && service docker start; then :
    else die 'Could not start Docker. Start the Docker service and retry.'; fi
    docker info >/dev/null 2>&1 || die 'Docker is not accessible. Check docker context, DOCKER_HOST and the service logs.'
}

prepare_env() {
    python3 - "$TAOHUB_ROOT" "$SELECTED_MODE" "$SELECTED_DEVICE" "${SELECTED_GID:-}" <<'PY'
import datetime, os, pathlib, re, shutil, sys, tempfile
root, mode, device, gid = sys.argv[1:]
root = pathlib.Path(root)
path = root / '.env'
if path.is_symlink():
    raise SystemExit('The installer needs a regular .env file. Manage the existing symlink manually before retrying.')
original = path.read_bytes() if path.exists() else None
raw = original if original is not None else (root / '.env.example').read_bytes()
text = raw.decode('utf-8')
start = '# BEGIN TAOHUB INSTALLER SETTINGS'
end = '# END TAOHUB INSTALLER SETTINGS'
starts = list(re.finditer(r'(?m)^' + re.escape(start) + r'\r?$', text))
ends = list(re.finditer(r'(?m)^' + re.escape(end) + r'\r?$', text))
if starts or ends:
    if len(starts) != 1 or len(ends) != 1 or ends[0].start() < starts[0].end():
        raise SystemExit('Malformed installer settings block in .env; original file was not changed.')
    stop = ends[0].end()
    if text[stop:stop+1] == '\n': stop += 1
    text = text[:starts[0].start()] + text[stop:]
block = start + '\nENCODER=' + ('vaapi' if mode == 'intel' else 'cpu') + '\n'
if mode == 'intel':
    block += 'VAAPI_DEVICE=' + device + '\nRENDER_GID=' + gid + '\n'
block += end + '\n'
if text and not text.endswith('\n'): text += '\n'
updated = (text + block).encode('utf-8')
if updated != original:
    if original is not None:
        backup = path.with_name('.env.bak.' + datetime.datetime.now(datetime.timezone.utc).strftime('%Y%m%dT%H%M%S%fZ'))
        shutil.copyfile(path, backup)
        backup.chmod(0o600)
        print('[TaoHub] Previous .env backed up to ' + backup.name)
    fd, temp = tempfile.mkstemp(prefix='.env.tmp.', dir=root)
    try:
        with os.fdopen(fd, 'wb') as stream:
            stream.write(updated)
        os.replace(temp, path)
    finally:
        if os.path.exists(temp): os.unlink(temp)
    print('[TaoHub] Saved .env with host-specific ' + mode + ' settings.')
else:
    print('[TaoHub] .env is already up to date.')
PY
}

detect_existing_https() {
    local container files containers
    # Preserve the HTTPS override when updating a deployment from this directory.
    containers=$(docker ps -aq --filter "label=com.docker.compose.project.working_dir=$TAOHUB_ROOT" --filter label=com.docker.compose.service=harbour-tv)
    while IFS= read -r container; do
        [[ -n "$container" ]] || continue
        files=$(docker inspect --format '{{index .Config.Labels "com.docker.compose.project.config_files"}}' "$container")
        if [[ "$files" == *compose.https.yaml* ]]; then USE_HTTPS=1; fi
        if [[ "$files" == *compose.system-ffmpeg.yaml* ]]; then USE_SYSTEM_FFMPEG=1; fi
        if [[ "$files" == *compose.avs.yaml* ]]; then USE_AVS_PLUS=1; fi
        if [[ "$files" == *compose.arib-fallback.yaml* ]]; then USE_ARIB_FALLBACK=1; fi
    done <<< "$containers"
    # Existing configured certificate paths also imply HTTPS; Compose validates values.
    if python3 - <<'PY'
import pathlib, re, sys
text = pathlib.Path('.env').read_text()
values = re.findall(r'(?m)^[ \t]*(?:export[ \t]+)?TLS_(?:CERT|KEY)_PATH[ \t]*=[ \t]*([^\r\n]*)', text)
sys.exit(0 if any(value.strip().strip("\"'") and not value.lstrip().startswith('#') for value in values) else 1)
PY
    then USE_HTTPS=1; fi
}

check_media_choice() {
    if ((USE_ARIB_FALLBACK)); then
        USE_SYSTEM_FFMPEG=1
        local arib_file
        for arib_file in compose.arib-fallback.yaml system-ffmpeg/arib-router; do
            [[ -f "$TAOHUB_ROOT/$arib_file" ]] || die "Missing $arib_file. Extract the complete TaoHub archive."
        done
    fi
    if ((USE_AVS_PLUS && USE_SYSTEM_FFMPEG)); then
        die '--avs-plus and the system FFmpeg overlay select different media tools; use only one.'
    fi
    if ((USE_AVS_PLUS)); then
        local file
        for file in compose.avs.yaml patches/ffmpeg-avs-plus.patch patches/avs-plus-SOURCE.json; do
            [[ -f "$TAOHUB_ROOT/$file" ]] || die "Missing $file. Extract the complete TaoHub archive."
        done
    fi
}

check_only() {
    local status=0 have_compose=0 have_python=0 compose_file=compose.cpu.yaml
    log "OS: $(platform) / $(machine); selected mode: $SELECTED_MODE ${SELECTED_DEVICE:-}"
    if [[ -f .env ]]; then log '.env exists'; else log '.env needs creation'; status=1; fi
    if docker compose version 2>/dev/null; then have_compose=1; else log 'Compose is missing'; status=1; fi
    if docker buildx version 2>/dev/null; then :; else log 'Buildx is missing'; status=1; fi
    if docker info >/dev/null 2>&1; then log 'Docker daemon is accessible'; else log 'Docker daemon is unavailable or needs sudo'; status=1; fi
    if command -v python3 >/dev/null 2>&1; then have_python=1; else log 'Python 3 is missing'; status=1; fi
    if [[ -f .env && ! -r .env ]]; then log '.env is not readable; use sudo for this check'; status=1; fi
    if [[ -r .env && "$have_compose" == 1 && "$have_python" == 1 ]]; then
        [[ "$SELECTED_MODE" != intel ]] || compose_file=compose.yaml
        detect_existing_https
        check_media_choice
        local config=(docker compose --project-directory "$TAOHUB_ROOT" --env-file "$TAOHUB_ROOT/.env" -f "$TAOHUB_ROOT/$compose_file")
        if ((USE_HTTPS)); then config+=(-f "$TAOHUB_ROOT/compose.https.yaml"); fi
        if ((USE_SYSTEM_FFMPEG)); then config+=(-f "$TAOHUB_ROOT/compose.system-ffmpeg.yaml"); fi
        if ((USE_AVS_PLUS)); then config+=(-f "$TAOHUB_ROOT/compose.avs.yaml"); fi
        if ((USE_ARIB_FALLBACK)); then config+=(-f "$TAOHUB_ROOT/compose.arib-fallback.yaml"); fi
        if "${config[@]}" config --quiet; then log 'Existing Compose configuration is valid'; else status=1; fi
    fi
    return "$status"
}

# Optional convenience feature: failure never replaces or disables HTTP.
tailscale_https_prepare() {
    HTTPS_OVERLAY=0
    [[ ${TAILSCALE_HTTPS:-auto} != off ]] || return 0
    if command -v python3 >/dev/null 2>&1 && [[ -f "$TAOHUB_ROOT/tailscale-https.py" ]]; then
        if python3 "$TAOHUB_ROOT/tailscale-https.py" prepare --directory "$TAOHUB_ROOT" --http-port "${1:-8787}"; then HTTPS_OVERLAY=1; fi
    else
        log 'Optional Tailscale HTTPS needs host Python 3 and Tailscale; HTTP remains available.'
    fi
}
tailscale_https_enable() {
    if (( ${HTTPS_OVERLAY:-0} )); then
        python3 "$TAOHUB_ROOT/tailscale-https.py" enable --directory "$TAOHUB_ROOT" --http-port "${1:-8787}" || log 'HTTPS setup is pending; HTTP remains available. See TAILSCALE-HTTPS.md.'
    fi
}

main() {
    local original_args=("$@")
    TAILSCALE_HTTPS=auto; MODE=auto DEVICE= CHECK=0 PREPARE_ONLY=0 SKIP_PACKAGES=0 USE_HTTPS=0 USE_SYSTEM_FFMPEG=0 USE_AVS_PLUS=0 USE_ARIB_FALLBACK=0 SELECTED_GID=
    while (($#)); do
        case "$1" in
            --mode) (($# >= 2)) || die '--mode needs auto, intel or cpu'; MODE=$2; shift 2 ;;
            --device) (($# >= 2)) || die '--device needs a path'; DEVICE=$2; shift 2 ;;
            --intel) MODE=intel; shift ;;
            --cpu) MODE=cpu; shift ;;
            --check) CHECK=1; shift ;;
            --prepare-only) PREPARE_ONLY=1; shift ;;
            --skip-packages) SKIP_PACKAGES=1; shift ;;
            --no-tailscale-https) TAILSCALE_HTTPS=off; shift ;;
            --https) USE_HTTPS=1; shift ;;
            --system-ffmpeg) USE_SYSTEM_FFMPEG=1; shift ;;
            --avs-plus) USE_AVS_PLUS=1; shift ;;
            --arib-fallback) USE_ARIB_FALLBACK=1; shift ;;
            -h|--help) usage; return ;;
            *) die "Unknown option: $1 (use --help)" ;;
        esac
    done
    check_media_choice
    case "$MODE" in auto|intel|cpu) : ;; *) die '--mode must be auto, intel or cpu' ;; esac
    [[ $(platform) == Linux ]] || die 'This installer runs on the target Linux host, not macOS or Windows.'
    cd -- "$TAOHUB_ROOT"
    local file
    for file in .env.example compose.yaml compose.cpu.yaml compose.https.yaml Dockerfile Dockerfile.cpu server.py web/index.html; do
        [[ -f "$file" ]] || die "Missing $file. Extract the complete TaoHub archive before running install.sh."
    done
    select_mode
    if ((CHECK)); then check_only; return; fi
    if [[ "$SELECTED_MODE" == intel && "$SELECTED_DEVICE" != /dev/dri/renderD128 ]]; then
        grep -Fq '${VAAPI_DEVICE' compose.yaml || die 'This render node needs the updated compose.yaml from the v0.20 archive.'
    fi
    if ! is_root; then
        command -v sudo >/dev/null 2>&1 || die 'Run this command as root (or install sudo).'
        elevate "${original_args[@]}"
        return
    fi
    install_prerequisites
    ensure_daemon
    prepare_env
    detect_existing_https
    check_media_choice
    if [[ "$SELECTED_MODE" == intel ]]; then
        export RENDER_GID="$SELECTED_GID" VAAPI_DEVICE="$SELECTED_DEVICE"
    fi
    local compose_file=compose.cpu.yaml protocol=http
    [[ "$SELECTED_MODE" != intel ]] || compose_file=compose.yaml
    COMPOSE=(docker compose --project-directory "$TAOHUB_ROOT" --env-file "$TAOHUB_ROOT/.env" -f "$TAOHUB_ROOT/$compose_file")
    if ((USE_HTTPS)); then COMPOSE+=(-f "$TAOHUB_ROOT/compose.https.yaml"); protocol=https; fi
    if ((USE_SYSTEM_FFMPEG)); then
        [[ $(machine) == x86_64 ]] || die 'The system FFmpeg overlay requires x86_64 Linux.'
        system_ffmpeg_ready || die 'Existing host FFmpeg/FFprobe and matching x86_64 libraries are required. See AVS-DRA.md.'
        for file in compose.system-ffmpeg.yaml Dockerfile.system-ffmpeg system-ffmpeg/ffmpeg system-ffmpeg/ffprobe; do
            [[ -f "$TAOHUB_ROOT/$file" ]] || die "Missing $file. Extract the complete TaoHub archive."
        done
        COMPOSE+=(-f "$TAOHUB_ROOT/compose.system-ffmpeg.yaml")
        log 'Preserving the host FFmpeg overlay; decoder support depends on the installed host binaries.'
    fi
    if ((USE_AVS_PLUS)); then
        COMPOSE+=(-f "$TAOHUB_ROOT/compose.avs.yaml")
        log 'Building the bundled AVS+ decoder; libaribcaption remains included.'
    fi
    if ((USE_ARIB_FALLBACK)); then
        COMPOSE+=(-f "$TAOHUB_ROOT/compose.arib-fallback.yaml")
        log 'Keeping the host AVS+/DRA pipeline; ARIB subtitles use bundled libaribcaption.'
    fi
    log "Using $compose_file${SELECTED_DEVICE:+ ($SELECTED_DEVICE, group $SELECTED_GID)}"
    "${COMPOSE[@]}" config --quiet
    if ((PREPARE_ONLY)); then
        log 'Prerequisites and configuration are ready. No TaoHub build or start was requested.'
        return
    fi
    if ((USE_HTTPS)); then log 'Built-in TLS selected; automatic Tailscale HTTP proxy skipped.'; else
        tailscale_https_prepare
        if ((HTTPS_OVERLAY)); then COMPOSE+=(-f "$TAOHUB_ROOT/compose.tailscale.yaml"); fi
    fi
    "${COMPOSE[@]}" up -d --build
    "${COMPOSE[@]}" ps
    tailscale_https_enable
    log "Compose has started TaoHub. Open $protocol://<server-ip>:8787"
    log 'Set your Tvheadend address in Connection settings. Create an administrator in Access control before exposing the service to the Internet.'
}

if [[ ${BASH_SOURCE[0]} == "$0" ]]; then
    trap 'printf "[TaoHub] Installation stopped near line %s. Fix the error above and run install.sh again.\n" "$LINENO" >&2' ERR
    main "$@"
fi
