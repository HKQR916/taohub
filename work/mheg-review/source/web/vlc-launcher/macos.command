#!/bin/bash
# Managed by TaoHub VLC. Run on the viewing Mac, without sudo.
set -euo pipefail
app="$HOME/Applications/TaoHub VLC Launcher.app"
identifier='local.taohub.vlc-launcher'
if [[ -e "$app" ]]; then
    current=$(/usr/libexec/PlistBuddy -c 'Print :CFBundleIdentifier' "$app/Contents/Info.plist" 2>/dev/null || true)
    [[ "$current" == "$identifier" ]] || { echo 'An unrelated app occupies the setup path.' >&2; exit 1; }
fi
if [[ ${1:-} == --uninstall ]]; then
    [[ ! -e "$app" ]] || rm -rf -- "$app"
    echo 'TaoHub VLC launcher removed. VLC itself was not changed.'; exit
fi
[[ $# == 0 ]] || { echo 'Usage: bash macos.command [--uninstall]' >&2; exit 1; }
[[ -d /Applications/VLC.app || -d "$HOME/Applications/VLC.app" ]] || { echo 'Install VLC in Applications first.' >&2; exit 1; }
task_tmp=$(mktemp -d); trap 'rm -rf -- "$task_tmp"' EXIT
cat > "$task_tmp/launcher.applescript" <<'APPLESCRIPT'
use framework "Foundation"
use scripting additions
on open location launchURI
    try
        set uriText to current application's NSString's stringWithString:launchURI
        set check to uriText's rangeOfString:"^taohub-vlc://open/[A-Za-z0-9_-]+$" options:(current application's NSRegularExpressionSearch)
        if (uriText's |length|()) > 8192 or (|length| of check) is not (uriText's |length|()) then return
        set payload to text 19 thru -1 of launchURI
        set dataText to current application's NSMutableString's stringWithString:payload
        dataText's replaceOccurrencesOfString:"-" withString:"+" options:0 range:{location:0, |length|:dataText's |length|()}
        dataText's replaceOccurrencesOfString:"_" withString:"/" options:0 range:{location:0, |length|:dataText's |length|()}
        repeat until (dataText's |length|()) mod 4 is 0
            dataText's appendString:"="
        end repeat
        set decodedData to current application's NSData's alloc()'s initWithBase64EncodedString:dataText options:0
        if decodedData is missing value then return
        set streamText to current application's NSString's alloc()'s initWithData:decodedData encoding:(current application's NSUTF8StringEncoding)
        if streamText is missing value then return
        set matchRange to streamText's rangeOfString:"^https?://[A-Za-z0-9._:\\[\\]-]+/(?:tvh/[a-f0-9]{32}/)?(?:hls/[a-f0-9]{32}/[a-f0-9]{48}/(?:master|index)\\.m3u8|ts/[a-f0-9]{32}/[a-f0-9]{48}/stream\\.ts)$" options:(current application's NSRegularExpressionSearch)
        if (|length| of matchRange) is not (streamText's |length|()) then return
        set streamURL to streamText as text
        tell application "VLC"
            OpenURL streamURL
            activate
        end tell
    end try
end open location
APPLESCRIPT
/usr/bin/osacompile -o "$task_tmp/Launcher.app" "$task_tmp/launcher.applescript"
plist="$task_tmp/Launcher.app/Contents/Info.plist"
/usr/libexec/PlistBuddy -c "Set :CFBundleIdentifier $identifier" "$plist" 2>/dev/null || /usr/libexec/PlistBuddy -c "Add :CFBundleIdentifier string $identifier" "$plist"
/usr/libexec/PlistBuddy -c 'Set :CFBundleName TaoHub VLC Launcher' "$plist" 2>/dev/null || /usr/libexec/PlistBuddy -c 'Add :CFBundleName string TaoHub VLC Launcher' "$plist"
/usr/libexec/PlistBuddy -c 'Add :CFBundleURLTypes array' "$plist"
/usr/libexec/PlistBuddy -c 'Add :CFBundleURLTypes:0 dict' "$plist"
/usr/libexec/PlistBuddy -c 'Add :CFBundleURLTypes:0:CFBundleURLSchemes array' "$plist"
/usr/libexec/PlistBuddy -c 'Add :CFBundleURLTypes:0:CFBundleURLSchemes:0 string taohub-vlc' "$plist"
mkdir -p "$HOME/Applications"
[[ ! -e "$app" ]] || rm -rf -- "$app"
mv "$task_tmp/Launcher.app" "$app"
/System/Library/Frameworks/CoreServices.framework/Frameworks/LaunchServices.framework/Support/lsregister -f "$app"
echo 'Installed for this user. Return to TaoHub and choose Open in VLC.'
