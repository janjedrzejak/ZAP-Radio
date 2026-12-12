$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $PSScriptRoot
$stage = Join-Path $root '.local\m5\inno'
$archive = Join-Path $stage 'innosetup-6.4.3.exe'
$compilerDir = Join-Path $stage 'compiler'
$compiler = Join-Path $compilerDir 'ISCC.exe'
$sha256 = 'f3c42116542c4cc57263c5ba6c4feabfc49fe771f2f98a79d2f7628b8762723b'
New-Item -ItemType Directory -Force -Path $stage | Out-Null
if (-not (Test-Path -LiteralPath $archive)) {
    $download = "$archive.partial"
    Invoke-WebRequest -UseBasicParsing -Uri 'https://github.com/jrsoftware/issrc/releases/download/is-6_4_3/innosetup-6.4.3.exe' -OutFile $download
    if ((Get-FileHash -LiteralPath $download -Algorithm SHA256).Hash -ne $sha256) {
        throw 'Inno Setup download checksum mismatch'
    }
    Move-Item -LiteralPath $download -Destination $archive
}
if ((Get-FileHash -LiteralPath $archive -Algorithm SHA256).Hash -ne $sha256) {
    throw 'Inno Setup archive checksum mismatch'
}
if (-not (Test-Path -LiteralPath $compiler)) {
    $log = Join-Path $stage 'compiler-setup.log'
    $flags = '/CURRENTUSER /VERYSILENT /SUPPRESSMSGBOXES /NORESTART /PORTABLE=1 /DIR="{0}" /LOG="{1}"' -f $compilerDir, $log
    $setup = Start-Process -FilePath $archive -ArgumentList $flags -WindowStyle Hidden -PassThru
    if (-not $setup.WaitForExit(60000)) {
        throw 'Inno Setup compiler extraction timed out'
    }
    $setup.Refresh()
    if ($setup.ExitCode -ne 0 -or -not (Test-Path -LiteralPath $compiler)) {
        throw "Inno Setup compiler extraction failed. Inspect $log"
    }
}
Write-Output $compiler
