$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $PSScriptRoot
$pin = Get-Content -Raw -LiteralPath (Join-Path $root 'packaging\ffmpeg-lock.json') | ConvertFrom-Json
$stage = Join-Path $root '.local\ffmpeg'
$archive = Join-Path $stage "$($pin.build).zip"
$upstream = Join-Path $stage $pin.build

function Assert-Archive([string] $File) {
    if ((Get-FileHash -LiteralPath $File -Algorithm SHA256).Hash -ne $pin.archive_sha256) {
        throw 'FFmpeg archive checksum mismatch'
    }
}

function Test-Staged([string] $Directory) {
    foreach ($entry in $pin.files.PSObject.Properties) {
        $path = Join-Path $Directory $entry.Name
        if (-not (Test-Path -LiteralPath $path -PathType Leaf) -or
            (Get-FileHash -LiteralPath $path -Algorithm SHA256).Hash -ne $entry.Value) {
            return $false
        }
    }
    return $true
}

New-Item -ItemType Directory -Force -Path $stage | Out-Null
if (-not (Test-Path -LiteralPath $archive)) {
    $download = "$archive.$([guid]::NewGuid().ToString('N')).partial"
    try {
        Invoke-WebRequest -UseBasicParsing -Uri $pin.archive_url -OutFile $download
        Assert-Archive $download
        Move-Item -LiteralPath $download -Destination $archive -Force
    } finally {
        if (Test-Path -LiteralPath $download) { Remove-Item -LiteralPath $download }
    }
}
Assert-Archive $archive

if (-not (Test-Staged $upstream)) {
    $scratch = Join-Path $stage ([guid]::NewGuid().ToString('N'))
    try {
        Expand-Archive -LiteralPath $archive -DestinationPath $scratch
        $source = Join-Path $scratch $pin.build
        if (-not (Test-Staged $source)) { throw 'FFmpeg archive members did not match their pins' }
        New-Item -ItemType Directory -Force -Path (Join-Path $upstream 'bin') | Out-Null
        foreach ($entry in $pin.files.PSObject.Properties) {
            Copy-Item -LiteralPath (Join-Path $source $entry.Name) -Destination (Join-Path $upstream $entry.Name) -Force
        }
    } finally {
        if (Test-Path -LiteralPath $scratch) { Remove-Item -LiteralPath $scratch -Recurse -Force }
    }
}
if (-not (Test-Staged $upstream)) { throw 'Staged FFmpeg files did not match their pins' }
$bin = Join-Path $upstream 'bin'
foreach ($file in Get-ChildItem -LiteralPath $bin -Filter '*.dll' -File) {
    if ("bin/$($file.Name)" -notin $pin.files.PSObject.Properties.Name) {
        throw "Unexpected DLL in the FFmpeg staging directory: $($file.Name)"
    }
}

Write-Output $bin
