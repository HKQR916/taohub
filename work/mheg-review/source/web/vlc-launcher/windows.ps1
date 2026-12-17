# Managed by TaoHub VLC. Run on the viewing Windows PC, without administrator rights.
param([switch]$Uninstall)
$ErrorActionPreference = 'Stop'
$dir = Join-Path $env:LOCALAPPDATA 'TaoHubVLC'
$handler = Join-Path $dir 'launcher.ps1'
$key = 'HKCU:\Software\Classes\taohub-vlc'
$marker = '# Managed by TaoHub VLC'
if ((Test-Path $handler) -and !(Get-Content -Raw $handler).Contains($marker)) { throw 'An unrelated file occupies the setup path.' }
if (Test-Path $key) {
    $cmd = (Get-ItemProperty "$key\shell\open\command" -ErrorAction SilentlyContinue).'(default)'
    if ($cmd -and !$cmd.Contains($handler)) { throw 'Another application owns this protocol.' }
}
if ($Uninstall) {
    if (Test-Path $key) { Remove-Item -Recurse $key }
    if (Test-Path $handler) { Remove-Item $handler }
    Write-Host 'TaoHub VLC launcher removed. VLC itself was not changed.'
    exit
}
New-Item -ItemType Directory -Force $dir | Out-Null
@'
# Managed by TaoHub VLC
param([Parameter(Mandatory=$true)][string]$LaunchUri)
$ErrorActionPreference = 'Stop'
try {
    if ($LaunchUri.Length -gt 8192 -or $LaunchUri -cnotmatch '^taohub-vlc://open/([A-Za-z0-9_-]+)$') { throw 'Invalid link' }
    $data = $Matches[1].Replace('-','+').Replace('_','/')
    $data += '=' * ((4 - $data.Length % 4) % 4)
    $url = [Text.Encoding]::ASCII.GetString([Convert]::FromBase64String($data))
    if ($url -cnotmatch '^https?://[A-Za-z0-9._:\[\]-]+/(?:tvh/[a-f0-9]{32}/)?(?:hls/[a-f0-9]{32}/[a-f0-9]{48}/(?:master|index)\.m3u8|ts/[a-f0-9]{32}/[a-f0-9]{48}/stream\.ts)$') { throw 'Invalid stream' }
    $parsed = [Uri]$url
    if (!$parsed.IsAbsoluteUri -or !$parsed.Host -or $parsed.UserInfo -or $parsed.Query -or $parsed.Fragment -or $parsed.Port -lt 1 -or $parsed.Port -gt 65535) { throw 'Invalid address' }
    $candidates = @("$env:ProgramFiles\VideoLAN\VLC\vlc.exe", "${env:ProgramFiles(x86)}\VideoLAN\VLC\vlc.exe", "$env:LOCALAPPDATA\Programs\VideoLAN\VLC\vlc.exe")
    $vlc = $candidates | Where-Object { Test-Path -LiteralPath $_ -PathType Leaf } | Select-Object -First 1
    if (!$vlc) { $vlc = (Get-Command vlc.exe -ErrorAction SilentlyContinue).Source }
    if (!$vlc) { throw 'Install VLC first' }
    $info = New-Object Diagnostics.ProcessStartInfo
    $info.FileName = $vlc
    $info.UseShellExecute = $false
    $info.Arguments = '-- "' + $url + '"'
    [Diagnostics.Process]::Start($info) | Out-Null
} catch { Write-Error 'Cannot open this TaoHub stream. Check VLC installation and use the playlist fallback.'; exit 1 }
'@ | Set-Content -Encoding UTF8 $handler
New-Item -Force $key | Out-Null
Set-Item $key 'URL:TaoHub VLC'
New-ItemProperty $key -Name 'URL Protocol' -Value '' -Force | Out-Null
New-Item -Force "$key\shell\open\command" | Out-Null
$ps = Join-Path $env:WINDIR 'System32\WindowsPowerShell\v1.0\powershell.exe'
Set-Item "$key\shell\open\command" ('"' + $ps + '" -NoProfile -ExecutionPolicy Bypass -File "' + $handler + '" -LaunchUri "%1"')
Write-Host 'Installed for this user. Return to TaoHub and choose Open in VLC.'
