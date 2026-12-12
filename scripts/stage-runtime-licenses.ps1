$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $PSScriptRoot
$stage = Join-Path $root '.local\m5\runtime-licenses'
$files = @(
    @{
        Name = 'LGPL-3.0-only.txt'
        Uri = 'https://raw.githubusercontent.com/qt/qtbase/v6.10.3/LICENSES/LGPL-3.0-only.txt'
        Hash = 'da7eabb7bafdf7d3ae5e9f223aa5bdc1eece45ac569dc21b3b037520b4464768'
    },
    @{
        Name = 'GPL-3.0-only.txt'
        Uri = 'https://raw.githubusercontent.com/qt/qtbase/v6.10.3/LICENSES/GPL-3.0-only.txt'
        Hash = '8ceb4b9ee5adedde47b31e975c1d90c73ad27b6b165a1dcd80c7c545eb65b903'
    },
    @{
        Name = 'COPYING.LGPLv2.1'
        Uri = 'https://raw.githubusercontent.com/FFmpeg/FFmpeg/n7.1.3/COPYING.LGPLv2.1'
        Hash = 'b634ab5640e258563c536e658cad87080553df6f34f62269a21d554844e58bfe'
    }
)
New-Item -ItemType Directory -Force -Path $stage | Out-Null
foreach ($file in $files) {
    $target = Join-Path $stage $file.Name
    if (-not (Test-Path -LiteralPath $target)) {
        $download = "$target.partial"
        Invoke-WebRequest -UseBasicParsing -Uri $file.Uri -OutFile $download
        if ((Get-FileHash -LiteralPath $download -Algorithm SHA256).Hash -ne $file.Hash) {
            throw "Downloaded license checksum mismatch: $($file.Name)"
        }
        Move-Item -LiteralPath $download -Destination $target
    }
    if ((Get-FileHash -LiteralPath $target -Algorithm SHA256).Hash -ne $file.Hash) {
        throw "Staged license checksum mismatch: $($file.Name)"
    }
}
Write-Output $stage
