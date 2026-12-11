#!/usr/bin/env bash
# Rendered into a version-pinned GitHub Release asset by build_release.py.
set -Eeuo pipefail
RELEASE_TAG='@RELEASE_TAG@'
ARCHIVE_SHA256='@ARCHIVE_SHA256@'
REPOSITORY='HKQR916/taohub'
log() { printf '[TaoHub] %s\n' "$*"; }
die() { printf '[TaoHub] ERROR: %s\n' "$*" >&2; exit 1; }
usage() {
 cat <<'HELP'
Usage: sudo bash install-taohub.sh [download options] [installer options]
  --platform auto|ubuntu|synology  Default: detect Synology DSM, otherwise Linux
  --directory PATH                New installation directory (default: ./harbour-tv)
  --download-only                 Verify and extract, without running the installer
  --help                          Show this help
Other arguments are forwarded to install.sh or install-synology.sh, e.g.:
  --avs-plus --intel --cpu --no-tailscale-https
New installations only. Existing directories are never overwritten.
Synology: install Container Manager / Docker in DSM Package Center first.
The source package builds media tools locally; it is not a prebuilt Docker image.
HELP
}
main() {
 local target_platform=auto destination="$PWD/harbour-tv" download_only=0 arg
 local -a forwarded=()
 while (($#));do
  case "$1" in
   --platform|--directory)
    (($#>=2)) || die "$1 needs a value."
    if [[ $1 == --platform ]];then target_platform=$2;else destination=$2;fi
    shift 2;;
   --download-only) download_only=1;shift;;
   --help|-h) usage;return;;
   --) shift;forwarded+=("$@");break;;
   *) forwarded+=("$1");shift;;
  esac
 done
 [[ $(uname -s) == Linux ]] || die 'Run this on the Linux / Synology server.'
 case "$target_platform" in auto|ubuntu|synology) :;;*) die 'Invalid --platform.';;esac
 if [[ $target_platform == auto ]];then
  if [[ -f /etc.defaults/VERSION && -f /etc/synoinfo.conf ]];then target_platform=synology;else target_platform=ubuntu;fi
 fi
 [[ $destination == /* ]] || destination="$PWD/$destination"
 [[ $destination != */ && $destination != *$'\n'* && $destination != */. && $destination != */.. ]] || die 'Choose a new named directory.'
 [[ ! -e $destination && ! -L $destination ]] || die 'Destination already exists; keep your existing settings, Compose files and data. Use the documented upgrade procedure.'
 if (( ! download_only ));then [[ $(id -u) == 0 ]] || die 'Run with sudo bash, or use --download-only.';fi
 for arg in curl tar sha256sum mktemp awk;do command -v "$arg" >/dev/null || die "Missing command: $arg";done
 [[ $RELEASE_TAG =~ ^v[0-9]+\.[0-9]+\.[0-9]+([.-][A-Za-z0-9.-]+)?$ && $ARCHIVE_SHA256 =~ ^[a-f0-9]{64}$ ]] || die 'Use the generated installer attached to a GitHub Release.'
 local parent=${destination%/*} name=${destination##*/} staging archive entry installer
 [[ -d $parent ]] || die 'The destination parent directory must already exist.'
 staging=$(mktemp -d "$parent/.taohub-download.XXXXXX")
 # Only this invocation's private staging directory is removed on exit.
 TAOHUB_DOWNLOAD_STAGE=$staging
 trap 'rm -rf -- "$TAOHUB_DOWNLOAD_STAGE"' EXIT
 archive="taohub-$RELEASE_TAG.tar.gz"
 log "Downloading $RELEASE_TAG for $target_platform..."
 curl --fail --location --proto '=https' --proto-redir '=https' --tlsv1.2 --retry 3 --connect-timeout 15 --max-time 1800 \
  "https://github.com/$REPOSITORY/releases/download/$RELEASE_TAG/$archive" -o "$staging/$archive"
 (cd "$staging"; printf '%s  %s\n' "$ARCHIVE_SHA256" "$archive" | sha256sum -c -) || die 'Archive checksum mismatch; nothing was installed.'
 tar -tzf "$staging/$archive" > "$staging/members"
 while IFS= read -r entry;do
  case "$entry" in harbour-tv/|harbour-tv/*) :;;*) die 'Unexpected archive root.';;esac
  case "/${entry%/}/" in *'/../'*|*'/./'*|*'//'*) die 'Unsafe archive path.';;esac
 done < "$staging/members"
 tar -tvzf "$staging/$archive" | awk 'substr($0,1,1)!="-" && substr($0,1,1)!="d" {bad=1} END {exit bad}' || die 'Archive contains unsupported links or special files.'
 tar -xzf "$staging/$archive" -C "$staging"
 for entry in install.sh install-synology.sh server.py .env.example;do [[ -f "$staging/harbour-tv/$entry" ]] || die "Incomplete package: $entry";done
 mkdir -- "$destination" || die 'Destination appeared during download; it was not overwritten.'
 # Include dotfiles, including .env.example, without overwriting an old install.
 shopt -s dotglob nullglob
 local -a payload=("$staging/harbour-tv/"*)
 mv -- "${payload[@]}" "$destination/"
 log "Verified and extracted to $destination"
 if (( download_only ));then log 'Download-only: no installer or service was started.';return;fi
 installer=install.sh
 [[ $target_platform != synology ]] || installer=install-synology.sh
 log "Running $installer (first build can take a while)..."
 bash "$destination/$installer" "${forwarded[@]}"
}
if [[ ${BASH_SOURCE[0]} == "$0" ]];then main "$@";fi
