# Windows x64 installer

Build on Windows x64 using locked Python 3.12 and project dependencies.
The build and rehearsal computer also needs the system runtime described below.

```powershell
uv sync --locked --extra dev --extra build
./scripts/install-ffmpeg.ps1
uv run --locked pyinstaller --clean --noconfirm packaging/zap-radio.spec
./installer/build.ps1
```

Staging checks the pinned archive and every shipped FFmpeg member.
PyInstaller copies those members as data. The installer build checks the
frozen bytes against the original pin and inspects direct and delayed PE
dependencies. It checks actual Windows startup and reports both tool versions
and configuration flags. The pinned compiler and runtime licenses are checked
during staging. With these inputs in place and the locked environment already
installed, an unsigned build can compile offline. Installation and media
processing run from local files under the current user.

The default output is `dist/installer/ZAP-Radio-0.1.0.15-x64.exe`.
It is an unsigned validation build without the ZST logo. On upgrade it
removes the previously installed logo and unused Qt PDF image handler from
the application directory. For an authorized school build, set
`ZAP_RADIO_INCLUDE_ZST_BRANDING=1` for the PyInstaller command with the
authorized artwork available in the checkout.

Keep the adjacent `.sha256`,
`.signatures.json`, `.payload-sha256.txt`, FFmpeg inventory, build flags and
notices together. Inside the package, `SHA256SUMS.txt` describes the final
installed payload. Signing and the Inno compile precede the installer hash.
PE evidence includes signature status, signer, timestamp signer and hashes
before and after optional signing.

Review the exact dependency sources and redistribution terms before posting
the executable for public download.

[Source references](CORRESPONDING_SOURCES.md) ·
[Build provenance and third-party notices](THIRD_PARTY_NOTICES.md) ·
[Deployment and rollback](../docs/DEPLOYMENT.md)

## Microsoft runtime prerequisite

The installer checks the x64 Visual C++ runtime DLLs in the Windows system
directory before installing. It requires version 14.44.35211.0 or later
because that is the runtime shipped and exercised with the previous
validation candidate. If the check fails, the interactive installer
displays the official download link. Unattended setup exits with an error
and records the link when logging is enabled.

Install Microsoft Visual C++ Redistributable v14 x64 separately from
Microsoft if necessary. After that preparation, installer and application
operation can be offline. Setup omits the Microsoft C++ and Windows UCRT
DLL copies and removes the app-local copies left by older ZAP Radio
installers. [Microsoft download and requirements](https://learn.microsoft.com/en-us/cpp/windows/latest-supported-vc-redist)

## Authorized signed build

On a controlled Windows build computer, use Windows SDK SignTool and the
approved signing identity available through the current build user's Windows
certificate store. A hardware provider may expose its certificate in the same
store. Use its authorized timestamp endpoint.

```powershell
./installer/build.ps1 -SignTool $AuthorizedSignToolPath `
  -CertificateThumbprint $AuthorizedThumbprint -TimestampUrl $AuthorizedTimestampUrl
```

The build preserves valid existing signatures. It signs the first-party EXE
and originally unsigned local FFmpeg EXEs and DLLs, then checks the
timestamped signatures before producing the payload manifest. Inno Setup
signs the installer and uninstaller. Verify the installed uninstaller in the
rehearsal. Signing depends on the approved certificate and timestamp
service. Successful Authenticode verification and Smart App Control
acceptance are separate results.

## Rehearse on Windows

Use a disposable Windows profile or machine. The default script accepts two
rehearsal packages built with `-Rehearsal` for a separate product ID. To
test the delivered production-format installer and a retained genuine prior
package, use `-Production` on that clean profile.

```powershell
./installer/rehearse.ps1 -Production -VerifyUnbranded -VerifySystemRuntime -PriorInstaller $VerifiedPriorInstaller `
  -CandidateInstaller 'dist/installer/ZAP-Radio-0.1.0.15-x64.exe'
```

The test checks installed payload hashes, QML startup, packaged FFmpeg and
FFprobe execution, an isolated synthetic WAV import and a validated PCM cache
with a restricted PATH. It checks per-user registration, preservation of
a synthetic SQLite profile and media, running-instance guard, upgrade,
rollback and uninstall. It retains installer logs, signature results and
media verification JSON in the specified work directory. The hosted scenario
uses a rebuilt integrated 0.1.0.14 app with its previous app-local runtime.
It checks that no Microsoft runtime copies remain in the new install after
update. Run the exact previous
installer and disconnect networking for the independent offline acceptance.
[Windows security evidence](../docs/DEPLOYMENT.md#windows-tool-execution-incident)
