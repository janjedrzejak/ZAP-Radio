param(
    [string] $Bundle,
    [string] $Compiler,
    [string] $OutputDirectory,
    [ValidatePattern('^\d+\.\d+\.\d+\.\d+$')]
    [string] $Version = '0.1.0.15',
    [switch] $Rehearsal,
    [string] $SignTool,
    [ValidatePattern('^[0-9A-Fa-f]{40}$')]
    [string] $CertificateThumbprint,
    [ValidatePattern('^https?://[A-Za-z0-9./:_-]+$')]
    [string] $TimestampUrl
)
$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $PSScriptRoot
if (-not $Bundle) { $Bundle = Join-Path $root 'dist\ZAP Radio' }
if (-not $OutputDirectory) { $OutputDirectory = Join-Path $root 'dist\installer' }
if (-not $Compiler) { $Compiler = & (Join-Path $root 'scripts\install-inno.ps1') }
$signed = [bool]($SignTool -or $CertificateThumbprint -or $TimestampUrl)
if ($signed) {
    if (-not ($SignTool -and $CertificateThumbprint -and $TimestampUrl)) {
        throw 'Signed builds require SignTool, CertificateThumbprint and TimestampUrl'
    }
    $SignTool = (Resolve-Path -LiteralPath $SignTool).Path
    $certificate = Get-Item -LiteralPath "Cert:\CurrentUser\My\$CertificateThumbprint"
    if (-not $certificate.HasPrivateKey) { throw 'The signing identity has no accessible private key' }
}
$Bundle = (Resolve-Path -LiteralPath $Bundle).Path
$Compiler = (Resolve-Path -LiteralPath $Compiler).Path
New-Item -ItemType Directory -Force -Path $OutputDirectory | Out-Null
$OutputDirectory = (Resolve-Path -LiteralPath $OutputDirectory).Path
$licenses = & (Join-Path $root 'scripts\stage-runtime-licenses.ps1')
$prefix = if ($Rehearsal) { 'ZAP-Radio-Rehearsal' } else { 'ZAP-Radio' }
$file = "$prefix-$Version-x64.exe"
$work = Join-Path $OutputDirectory ".build-$([guid]::NewGuid().ToString('N'))"
$payload = Join-Path $work 'payload'

function Get-SignatureEvidence([string] $Path, [string] $Name) {
    $signature = Get-AuthenticodeSignature -LiteralPath $Path
    return [ordered]@{
        file = $Name
        file_version = (Get-Item -LiteralPath $Path).VersionInfo.FileVersion
        sha256 = (Get-FileHash -LiteralPath $Path -Algorithm SHA256).Hash.ToLowerInvariant()
        status = $signature.Status.ToString()
        signature_type = $signature.SignatureType.ToString()
        signer = $signature.SignerCertificate.Subject
        signer_thumbprint = $signature.SignerCertificate.Thumbprint
        timestamp_signer = $signature.TimeStamperCertificate.Subject
    }
}

function Assert-ReleaseSignature($Evidence) {
    if ($Evidence.status -ne 'Valid' -or
        $Evidence.signer_thumbprint -ne $CertificateThumbprint -or -not $Evidence.timestamp_signer) {
        throw "Expected a valid timestamped release signature: $($Evidence.file)"
    }
}

New-Item -ItemType Directory -Path $payload -Force | Out-Null
try {
    Copy-Item -LiteralPath (Join-Path $Bundle 'ZAP Radio.exe'), (Join-Path $Bundle '_internal') `
        -Destination $payload -Recurse
    $python = Join-Path $root '.venv\Scripts\python.exe'
    & $python (Join-Path $PSScriptRoot 'verify_ffmpeg.py') $payload
    if ($LASTEXITCODE -ne 0) { throw 'The frozen FFmpeg payload could not be verified' }

    $files = Get-ChildItem -LiteralPath $payload -Recurse -File |
        Where-Object { $_.Extension -in '.exe', '.dll', '.pyd' } | Sort-Object FullName
    $signatures = foreach ($binary in $files) {
        $name = $binary.FullName.Substring($payload.Length + 1).Replace('\', '/')
        $before = Get-SignatureEvidence $binary.FullName $name
        $after = $before
        $signTarget = $name -eq 'ZAP Radio.exe' -or $name.StartsWith('_internal/zap_radio/tools/ffmpeg/')
        if ($signed -and $signTarget) {
            if ($before.status -eq 'NotSigned') {
                & $SignTool sign /sha1 $CertificateThumbprint /fd SHA256 /tr $TimestampUrl /td SHA256 $binary.FullName | Out-Host
                if ($LASTEXITCODE -ne 0) { throw "Signing failed: $name" }
                $after = Get-SignatureEvidence $binary.FullName $name
                Assert-ReleaseSignature $after
            } elseif ($before.status -ne 'Valid') {
                throw "Existing signature failed verification: $name ($($before.status))"
            }
        }
        [ordered]@{ before = $before; after = $after }
    }
    $mode = if ($signed) { 'signed-release' } else { 'unsigned-validation' }
    $report = [ordered]@{
        version = $Version
        mode = $mode
        rehearsal = [bool]$Rehearsal
        payload = @($signatures)
        uninstaller = 'Verify the installed uninstaller in rehearsal'
    }
    $report | ConvertTo-Json -Depth 6 |
        Set-Content -Encoding utf8 -LiteralPath (Join-Path $payload 'licenses\payload-signatures.json')
    & $python (Join-Path $PSScriptRoot 'prepare_bundle.py') $payload (Split-Path -Parent $Compiler) $licenses
    if ($LASTEXITCODE -ne 0) { throw 'Bundle inventory or third-party notices could not be prepared' }

    $definitions = @("/DBundleDir=$payload", "/DPackageOutput=$work", "/DPackageVersion=$Version")
    if ($Rehearsal) { $definitions += '/DRehearsal' }
    $logo = Join-Path $payload '_internal\zap_radio\resources\branding\zst-logo.png'
    if (Test-Path -LiteralPath $logo -PathType Leaf) { $definitions += '/DIncludeZstBranding' }
    if ($signed) {
        # Inno expands $q to a quote and $f to the file it needs signed.
        if ($SignTool.Contains('$')) { throw 'SignTool path must not contain an Inno placeholder' }
        $definitions += '/DSignedRelease'
        $definitions += ('/SZapSign=$q{0}$q sign /sha1 {1} /fd SHA256 /tr {2} /td SHA256 $f' -f
            $SignTool, $CertificateThumbprint, $TimestampUrl)
    }
    & $Compiler /Qp @definitions (Join-Path $PSScriptRoot 'zap-radio.iss')
    if ($LASTEXITCODE -ne 0) { throw 'Inno Setup did not build the installer' }

    $exe = Join-Path $work $file
    $report.installer = Get-SignatureEvidence $exe $file
    if ($signed) { Assert-ReleaseSignature $report.installer }
    $hash = $report.installer.sha256
    Set-Content -LiteralPath "$exe.sha256" -Encoding ascii -Value "$hash  $file"
    $report | ConvertTo-Json -Depth 6 | Set-Content -LiteralPath "$exe.signatures.json" -Encoding utf8
    $evidence = @{
        'payload-sha256.txt' = Join-Path $payload 'SHA256SUMS.txt'
        'ffmpeg.json' = Join-Path $payload 'licenses\ffmpeg-inventory.json'
        'ffmpeg-build.txt' = Join-Path $payload 'licenses\ffmpeg-tools-build.txt'
        'qt-ffmpeg-build.txt' = Join-Path $payload 'licenses\qt-ffmpeg-build.txt'
        'notices.md' = Join-Path $payload 'licenses\NOTICE.md'
        'corresponding-sources.md' = Join-Path $payload 'licenses\CORRESPONDING_SOURCES.md'
        'qt-package-metadata.json' = Join-Path $payload 'licenses\qt-package-metadata.json'
    }
    foreach ($entry in $evidence.GetEnumerator()) {
        Copy-Item -LiteralPath $entry.Value -Destination "$exe.$($entry.Name)"
    }
    foreach ($output in Get-ChildItem -LiteralPath $work -File -Filter "$file*") {
        Move-Item -LiteralPath $output.FullName -Destination $OutputDirectory -Force
    }
    Write-Output (Join-Path $OutputDirectory $file)
} finally {
    Remove-Item -LiteralPath $work -Recurse -Force
}
