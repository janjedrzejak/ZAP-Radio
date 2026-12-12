param(
    [string] $Bundle,
    [string] $Compiler,
    [string] $OutputDirectory,
    [ValidatePattern('^\d+\.\d+\.\d+\.\d+$')]
    [string] $Version = '0.1.0.10',
    [switch] $Rehearsal
)
$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $PSScriptRoot
if (-not $Bundle) { $Bundle = Join-Path $root 'dist\ZAP Radio' }
if (-not $OutputDirectory) { $OutputDirectory = Join-Path $root 'dist\installer' }
if (-not $Compiler) { $Compiler = & (Join-Path $root 'scripts\install-inno.ps1') }
$Bundle = (Resolve-Path -LiteralPath $Bundle).Path
$Compiler = (Resolve-Path -LiteralPath $Compiler).Path
New-Item -ItemType Directory -Force -Path $OutputDirectory | Out-Null
$OutputDirectory = (Resolve-Path -LiteralPath $OutputDirectory).Path
$licenses = & (Join-Path $root 'scripts\stage-runtime-licenses.ps1')

$python = Join-Path $root '.venv\Scripts\python.exe'
& $python (Join-Path $PSScriptRoot 'prepare_bundle.py') $Bundle (Split-Path -Parent $Compiler) $licenses
if ($LASTEXITCODE -ne 0) { throw 'Bundle inventory or third-party notices could not be prepared' }

$definitions = @("/DBundleDir=$Bundle", "/DPackageOutput=$OutputDirectory", "/DPackageVersion=$Version")
if ($Rehearsal) { $definitions += '/DRehearsal' }
& $Compiler /Qp @definitions (Join-Path $PSScriptRoot 'zap-radio.iss')
if ($LASTEXITCODE -ne 0) { throw 'Inno Setup did not build the installer' }
$prefix = if ($Rehearsal) { 'ZAP-Radio-Rehearsal' } else { 'ZAP-Radio' }
$file = "$prefix-$Version-x64.exe"
$exe = Join-Path $OutputDirectory $file
$hash = (Get-FileHash -LiteralPath $exe -Algorithm SHA256).Hash.ToLowerInvariant()
Set-Content -LiteralPath "$exe.sha256" -Encoding ascii -Value "$hash  $file"
Write-Output $exe
