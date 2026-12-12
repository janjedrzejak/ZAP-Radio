$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $PSScriptRoot
$version = 'ffmpeg-n8.1.4-3-gdda796fddf-win64-lgpl-shared-8.1'
$hash = 'c23b5bc8b4da3f48779d358ea01f670d42ab00e13905cc439209c57b62017618'
$stage = Join-Path $root '.local\ffmpeg'
$archive = Join-Path $stage "$version.zip"
$upstream = Join-Path $stage $version
New-Item -ItemType Directory -Force -Path $stage | Out-Null
if (-not (Test-Path -LiteralPath $archive)) {
    $download = "$archive.partial"
    Invoke-WebRequest -UseBasicParsing -Uri "https://github.com/FFmpeg-Builds/FFmpeg-Builds/releases/download/autobuild-2026-12-05-12-43/$version.zip" -OutFile $download
    if ((Get-FileHash -LiteralPath $download -Algorithm SHA256).Hash -ne $hash) {
        throw 'FFmpeg archive checksum mismatch'
    }
    Move-Item -LiteralPath $download -Destination $archive
}
if ((Get-FileHash -LiteralPath $archive -Algorithm SHA256).Hash -ne $hash) {
    throw 'FFmpeg archive checksum mismatch'
}
if (-not (Test-Path -LiteralPath (Join-Path $upstream 'bin\ffprobe.exe'))) {
    Expand-Archive -LiteralPath $archive -DestinationPath $stage -Force
}
$bin = Join-Path $upstream 'bin'
if (-not (Test-Path -LiteralPath (Join-Path $bin 'ffmpeg.exe')) -or
    -not (Test-Path -LiteralPath (Join-Path $bin 'ffprobe.exe'))) {
    throw 'Pinned executables were not found in the verified archive'
}
Write-Output $bin
