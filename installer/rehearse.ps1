param(
    [Parameter(Mandatory)] [string] $PriorInstaller,
    [Parameter(Mandatory)] [string] $CandidateInstaller,
    [string] $WorkDirectory
)
$ErrorActionPreference = 'Stop'
if (-not $WorkDirectory) {
    $WorkDirectory = Join-Path (Split-Path -Parent $PSScriptRoot) ".local\m5\rehearsal-$([guid]::NewGuid().ToString('N'))"
}
$PriorInstaller = (Resolve-Path -LiteralPath $PriorInstaller).Path
$CandidateInstaller = (Resolve-Path -LiteralPath $CandidateInstaller).Path
if (($PriorInstaller -notmatch 'Rehearsal-([\d.]+)-x64\.exe$')) { throw 'Use an isolated rehearsal installer' }
$priorVersion = $Matches[1]
if (($CandidateInstaller -notmatch 'Rehearsal-([\d.]+)-x64\.exe$')) { throw 'Use an isolated rehearsal installer' }
$candidateVersion = $Matches[1]
if ([version]$candidateVersion -le [version]$priorVersion) { throw 'Candidate version must be newer' }
New-Item -ItemType Directory -Path $WorkDirectory | Out-Null
$work = (Resolve-Path -LiteralPath $WorkDirectory).Path
$install = Join-Path $work 'Installed Radio with spaces'
$profile = Join-Path $work 'Simulated profile outside the installation'
$registration = 'HKCU:\Software\Microsoft\Windows\CurrentVersion\Uninstall\{78EACE02-B059-4229-85F5-347BC33BA2D9}_is1'
$runKey = 'HKCU:\Software\Microsoft\Windows\CurrentVersion\Run'
$runValue = 'ZAP Radio Installer Rehearsal'
function Get-StartupCommand {
    $key = Get-Item -LiteralPath $runKey -ErrorAction SilentlyContinue
    if ($key) { return $key.GetValue($runValue) }
}
if ((Test-Path -LiteralPath $registration) -or $null -ne (Get-StartupCommand)) {
    throw 'The rehearsal registry entries must be clear before testing'
}
New-Item -ItemType Directory -Path $profile | Out-Null
$sentinel = Join-Path $profile 'radio.sqlite3'
Set-Content -LiteralPath $sentinel -Encoding ascii -Value 'Synthetic profile marker'
$sentinelHash = (Get-FileHash -LiteralPath $sentinel).Hash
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
    if ((Get-FileHash -LiteralPath $sentinel).Hash -ne $sentinelHash) {
        throw 'Installer operation changed the simulated profile'
    }
}

function Assert-Installed([string] $Version) {
    $properties = Get-ItemProperty -LiteralPath $registration
    if ($properties.DisplayVersion -ne $Version -or $properties.InstallLocation.TrimEnd('\') -ne $install) {
        throw 'The per-user registration has the wrong version or location'
    }
    $reference = Get-Content -LiteralPath (Join-Path $install 'SHA256SUMS.txt') |
        Where-Object { $_.EndsWith("  $qmlRelativePath") }
    if (-not $reference -or (Get-FileHash -LiteralPath $qmlFile).Hash -ne $reference.Substring(0, 64)) {
        throw 'Application file did not match the payload inventory'
    }
    Assert-Profile
}

function Smoke {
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

if ((Setup $PriorInstaller '01-install') -ne 0) { throw 'Initial installation failed' }
Assert-Installed $priorVersion
Smoke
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
Smoke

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
Smoke
Uninstall '06-cleanup'
Write-Output 'Passed per-user install, running guard, upgrade, startup cleanup, rollback and uninstall.'
