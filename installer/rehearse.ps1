param(
    [Parameter(Mandatory)] [string] $PriorInstaller,
    [Parameter(Mandatory)] [string] $CandidateInstaller,
    [string] $WorkDirectory,
    [switch] $Production,
    [switch] $VerifyUnbranded,
    [switch] $VerifySystemRuntime
)
$ErrorActionPreference = 'Stop'
if (-not $WorkDirectory) {
    $WorkDirectory = Join-Path (Split-Path -Parent $PSScriptRoot) ".local\m5\rehearsal-$([guid]::NewGuid().ToString('N'))"
}
$PriorInstaller = (Resolve-Path -LiteralPath $PriorInstaller).Path
$CandidateInstaller = (Resolve-Path -LiteralPath $CandidateInstaller).Path
$kind = if ($Production) { 'ZAP-Radio' } else { 'ZAP-Radio-Rehearsal' }
$pattern = '^{0}-([\d.]+)-x64\.exe$' -f $kind
if ((Split-Path -Leaf $PriorInstaller) -notmatch $pattern) { throw 'Unexpected prior installer name' }
$priorVersion = $Matches[1]
if ((Split-Path -Leaf $CandidateInstaller) -notmatch $pattern) { throw 'Unexpected candidate installer name' }
$candidateVersion = $Matches[1]
if ([version]$candidateVersion -le [version]$priorVersion) { throw 'Candidate version must be newer' }
New-Item -ItemType Directory -Path $WorkDirectory | Out-Null
$work = (Resolve-Path -LiteralPath $WorkDirectory).Path
$install = Join-Path $work 'Installed Radio with spaces'
$profile = Join-Path $work 'Synthetic profile outside the installation'
$registration = 'HKCU:\Software\Microsoft\Windows\CurrentVersion\Uninstall\{78EACE02-B059-4229-85F5-347BC33BA2D9}_is1'
$runKey = 'HKCU:\Software\Microsoft\Windows\CurrentVersion\Run'
$runValue = 'ZAP Radio Installer Rehearsal'
if ($Production) {
    $registration = 'HKCU:\Software\Microsoft\Windows\CurrentVersion\Uninstall\{59904188-E93F-4913-899D-327D7A2CB00C}_is1'
    $runValue = 'ZAP Radio'
}
function Get-StartupCommand {
    $key = Get-Item -LiteralPath $runKey -ErrorAction SilentlyContinue
    if ($key) { return $key.GetValue($runValue) }
}
if ((Test-Path -LiteralPath $registration) -or $null -ne (Get-StartupCommand)) {
    throw 'The rehearsal registry entries must be clear before testing'
}
$profileHashes = @{}
$application = Join-Path $install 'ZAP Radio.exe'
$qmlRelativePath = '_internal/zap_radio/ui/qml/Main.qml'
$qmlFile = Join-Path $install $qmlRelativePath
$flags = '/VERYSILENT /SUPPRESSMSGBOXES /NORESTART /LANG=polish'

function Run-Process([string] $Program, [string] $Arguments, [int] $TimeoutSeconds = 120) {
    $process = Start-Process -FilePath $Program -ArgumentList $Arguments -WindowStyle Hidden -PassThru
    if (-not $process.WaitForExit($TimeoutSeconds * 1000)) {
        Stop-Process -Id $process.Id -ErrorAction SilentlyContinue
        throw "Timed out: $Program"
    }
    $process.Refresh()
    return $process.ExitCode
}

function Setup([string] $Installer, [string] $Label) {
    $log = Join-Path $work "$Label.log"
    return Run-Process $Installer "$flags /DIR=`"$install`" /LOG=`"$log`""
}

function Assert-Profile {
    foreach ($entry in $profileHashes.GetEnumerator()) {
        if ((Get-FileHash -LiteralPath $entry.Key).Hash -ne $entry.Value) {
            throw "Installer operation changed the synthetic profile: $($entry.Key)"
        }
    }
}

function Assert-Installed([string] $Version) {
    $properties = Get-ItemProperty -LiteralPath $registration
    if ($properties.DisplayVersion -ne $Version -or $properties.InstallLocation.TrimEnd('\') -ne $install) {
        throw 'The per-user registration has the wrong version or location'
    }
    $manifest = Get-Content -LiteralPath (Join-Path $install 'SHA256SUMS.txt')
    if (-not ($manifest | Where-Object { $_.EndsWith("  $qmlRelativePath") })) {
        throw 'Application file was missing from the payload inventory'
    }
    foreach ($line in $manifest) {
        if ($line -notmatch '^([0-9a-f]{64})  (.+)$') { throw 'Invalid payload inventory entry' }
        $digest = $Matches[1]
        $relative = $Matches[2]
        $path = [IO.Path]::GetFullPath((Join-Path $install $relative))
        if (-not $path.StartsWith("$install\", [StringComparison]::OrdinalIgnoreCase) -or
            (Get-FileHash -LiteralPath $path).Hash -ne $digest) {
            throw "Installed file did not match the payload inventory: $relative"
        }
    }
    Assert-Profile
}

function Assert-NoApplicationRuntime {
    if (-not $VerifySystemRuntime) { return }
    $runtimeDll = '^(api-ms-win-.*|ext-ms-win-.*|ucrtbase|msvcp140.*|vcruntime140.*|concrt140|vccorlib140|vcomp140|mfcm?140.*)\.dll$'
    $files = @(Get-ChildItem -LiteralPath (Join-Path $install '_internal') -Recurse -File |
        Where-Object { $_.Name -match $runtimeDll })
    if ($files.Count -gt 0) {
        throw "Unexpected application-local Windows runtime files: $($files.Name -join ', ')"
    }
}

function Assert-UnbrandedCandidate {
    if (-not $VerifyUnbranded) { return }
    foreach ($relative in @(
        '_internal\zap_radio\resources\branding\zst-logo.png',
        '_internal\PySide6\plugins\imageformats\qpdf.dll',
        '_internal\PySide6\Qt6Pdf.dll'
    )) {
        if (Test-Path -LiteralPath (Join-Path $install $relative)) {
            throw "Unexpected file in the unbranded candidate: $relative"
        }
    }
    foreach ($name in 'ZAP-Radio-MIT.txt', 'ZAP-Radio-NOTICE.md', 'CORRESPONDING_SOURCES.md') {
        if (-not (Test-Path -LiteralPath (Join-Path $install "licenses\$name") -PathType Leaf)) {
            throw "Missing application license notice: $name"
        }
    }
}

function Smoke([string] $MediaProfile) {
    $oldPath = $env:Path
    $oldQpa = $env:QT_QPA_PLATFORM
    $oldBackend = $env:QT_QUICK_BACKEND
    try {
        $env:Path = "$env:SystemRoot\System32;$env:SystemRoot"
        $env:QT_QPA_PLATFORM = 'offscreen'
        $env:QT_QUICK_BACKEND = 'software'
        if ((Run-Process $application '--smoke-test' 30) -ne 0) {
            throw 'The installed application failed to start with a restricted PATH'
        }
        if ((Run-Process $application "--verify-installed-media `"$MediaProfile`"" 60) -ne 0) {
            throw "Installed import and normalization failed. See evidence under $MediaProfile"
        }
        $evidence = Get-Content -Raw -LiteralPath (Join-Path $MediaProfile 'media-verification.json') | ConvertFrom-Json
        foreach ($tool in 'ffmpeg', 'ffprobe') {
            $expected = Join-Path $install "_internal\zap_radio\tools\ffmpeg\$tool.exe"
            if ($evidence.executables.$tool -ne $expected) { throw "Unexpected location of $tool" }
        }
        $cache = Join-Path (Join-Path $MediaProfile 'normalized') $evidence.validated_cache
        if ((Get-FileHash -LiteralPath $cache).Hash -ne $evidence.validated_cache_sha256) {
            throw 'Validated cache evidence did not match the artifact'
        }
    } finally {
        $env:Path = $oldPath
        $env:QT_QPA_PLATFORM = $oldQpa
        $env:QT_QUICK_BACKEND = $oldBackend
    }
}

function Uninstall([string] $Label) {
    $uninstaller = Get-ChildItem -LiteralPath $install -Filter 'unins*.exe' | Select-Object -First 1
    $log = Join-Path $work "$Label.log"
    if ((Run-Process $uninstaller.FullName "$flags /LOG=`"$log`"") -ne 0) {
        throw 'Uninstall failed'
    }
    # Inno Setup runs the final removal phase in a separate process.
    $deadline = [DateTime]::UtcNow.AddSeconds(10)
    while ((Test-Path -LiteralPath $install) -and [DateTime]::UtcNow -lt $deadline) {
        Start-Sleep -Milliseconds 100
    }
    if ((Test-Path -LiteralPath $install) -or (Test-Path -LiteralPath $registration)) {
        throw 'Uninstall left the installed program or its registration'
    }
    Assert-Profile
}

if ((Setup $CandidateInstaller '00-fresh-candidate') -ne 0) { throw 'Fresh candidate installation failed' }
Assert-Installed $candidateVersion
Assert-UnbrandedCandidate
Assert-NoApplicationRuntime
$setupSignature = Get-AuthenticodeSignature -LiteralPath $CandidateInstaller
$uninstaller = Get-ChildItem -LiteralPath $install -Filter 'unins*.exe' | Select-Object -First 1
$uninstallSignature = Get-AuthenticodeSignature -LiteralPath $uninstaller.FullName
[ordered]@{
    installer = $setupSignature.Status.ToString()
    uninstaller = $uninstallSignature.Status.ToString()
    uninstaller_signer_thumbprint = $uninstallSignature.SignerCertificate.Thumbprint
    uninstaller_timestamp_signer = $uninstallSignature.TimeStamperCertificate.Subject
} | ConvertTo-Json | Set-Content -Encoding utf8 -LiteralPath (Join-Path $work 'installed-signatures.json')
if ($setupSignature.Status -eq 'Valid' -and ($uninstallSignature.Status -ne 'Valid' -or
    $setupSignature.SignerCertificate.Thumbprint -ne $uninstallSignature.SignerCertificate.Thumbprint -or
    -not $uninstallSignature.TimeStamperCertificate)) {
    throw 'The installed uninstaller signature did not match the signed installer'
}
Smoke $profile
foreach ($saved in Get-ChildItem -LiteralPath $profile -File -Recurse) {
    $profileHashes[$saved.FullName] = (Get-FileHash -LiteralPath $saved.FullName).Hash
}
Uninstall '00-fresh-uninstall'

if ((Setup $PriorInstaller '01-install') -ne 0) { throw 'Initial installation failed' }
Assert-Installed $priorVersion
$mutex = [System.Threading.Mutex]::new($false, 'Local\ZAP-Radio-Installer')
try {
    if ((Setup $CandidateInstaller '02-running-guard') -eq 0) {
        throw 'Installer replaced a running application'
    }
    Assert-Installed $priorVersion
} finally {
    $mutex.Dispose()
}

Add-Content -LiteralPath $qmlFile -Value '// Rehearsal local edit before upgrade'
if ((Setup $CandidateInstaller '03-upgrade') -ne 0) { throw 'Upgrade failed' }
Assert-Installed $candidateVersion
Assert-UnbrandedCandidate
Assert-NoApplicationRuntime
Smoke (Join-Path $work 'Post-upgrade synthetic profile')

if (-not (Test-Path -LiteralPath $runKey)) { New-Item -Path $runKey | Out-Null }
$command = '"{0}" --background' -f $application
Set-ItemProperty -LiteralPath $runKey -Name $runValue -Value $command
try {
    Uninstall '04-uninstall'
    if ($null -ne (Get-StartupCommand)) {
        throw 'Uninstall did not remove the corresponding startup registration'
    }
} finally {
    if ((Get-StartupCommand) -eq $command) {
        Remove-ItemProperty -LiteralPath $runKey -Name $runValue
    }
}

if ((Setup $PriorInstaller '05-rollback') -ne 0) { throw 'Rollback installation failed' }
Assert-Installed $priorVersion
Uninstall '06-cleanup'
Write-Output 'Passed fresh install, packaged import and normalization, profile preservation, running guard, upgrade, rollback and uninstall.'
