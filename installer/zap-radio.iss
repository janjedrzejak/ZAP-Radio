#ifndef BundleDir
  #error BundleDir must be defined
#endif
#ifndef PackageOutput
  #error PackageOutput must be defined
#endif
#ifndef PackageVersion
  #error PackageVersion must be defined
#endif

#ifdef Rehearsal
  #define ProductName "ZAP Radio Installer Rehearsal"
  #define ProductId "{{78EACE02-B059-4229-85F5-347BC33BA2D9}"
  #define SetupName "ZAP-Radio-Rehearsal-" + PackageVersion + "-x64"
#else
  #define ProductName "ZAP Radio"
  #define ProductId "{{59904188-E93F-4913-899D-327D7A2CB00C}"
  #define SetupName "ZAP-Radio-" + PackageVersion + "-x64"
#endif

[Setup]
AppId={#ProductId}
AppName={#ProductName}
AppVersion={#PackageVersion}
VersionInfoVersion={#PackageVersion}
DefaultDirName={localappdata}\Programs\{#ProductName}
DefaultGroupName={#ProductName}
DisableProgramGroupPage=yes
PrivilegesRequired=lowest
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
MinVersion=10.0.17763
AppMutex=Local\ZAP-Radio-Installer
CloseApplications=no
RestartApplications=no
UninstallDisplayIcon={app}\ZAP Radio.exe
OutputDir={#PackageOutput}
OutputBaseFilename={#SetupName}
Compression=lzma2/fast
SolidCompression=yes
#ifdef SignedRelease
SignTool=ZapSign
SignedUninstaller=yes
#endif

[Languages]
Name: "polish"; MessagesFile: "compiler:Languages\Polish.isl"
Name: "english"; MessagesFile: "compiler:Default.isl"

[CustomMessages]
polish.VisualCppRequired=ZAP Radio wymaga Microsoft Visual C++ Redistributable x64 w wersji %1 lub nowszej. Pobierz pakiet Microsoftu, zainstaluj go i uruchom ponownie instalator ZAP Radio.%n%n%2%n%nCzy otworzyć oficjalny link do pobrania?
english.VisualCppRequired=ZAP Radio requires Microsoft Visual C++ Redistributable x64 version %1 or later. Download and install it, then run ZAP Radio Setup again.%n%n%2%n%nOpen the official download link?
polish.VisualCppOpenFailed=Nie udało się otworzyć przeglądarki. Użyj oficjalnego adresu pobrania Microsoftu:%n%n%1
english.VisualCppOpenFailed=The browser could not be opened. Use the official Microsoft download URL:%n%n%1

[Files]
Source: "{#BundleDir}\ZAP Radio.exe"; DestDir: "{app}"; Flags: ignoreversion
Source: "{#BundleDir}\_internal\*"; DestDir: "{app}\_internal"; Flags: ignoreversion recursesubdirs createallsubdirs
Source: "{#BundleDir}\licenses\*"; DestDir: "{app}\licenses"; Flags: ignoreversion recursesubdirs createallsubdirs
Source: "{#BundleDir}\SHA256SUMS.txt"; DestDir: "{app}"; Flags: ignoreversion

[InstallDelete]
#ifndef IncludeZstBranding
Type: files; Name: "{app}\_internal\zap_radio\resources\branding\zst-logo.png"
#endif
Type: files; Name: "{app}\_internal\PySide6\plugins\imageformats\qpdf.dll"
Type: files; Name: "{app}\_internal\PySide6\Qt6Pdf.dll"

Type: files; Name: "{app}\_internal\api-ms-win-*.dll"
Type: files; Name: "{app}\_internal\ext-ms-win-*.dll"
Type: files; Name: "{app}\_internal\ucrtbase.dll"
Type: files; Name: "{app}\_internal\msvcp140*.dll"
Type: files; Name: "{app}\_internal\vcruntime140*.dll"
Type: files; Name: "{app}\_internal\PySide6\msvcp140*.dll"
Type: files; Name: "{app}\_internal\PySide6\vcruntime140*.dll"
Type: files; Name: "{app}\_internal\shiboken6\msvcp140*.dll"
Type: files; Name: "{app}\_internal\shiboken6\vcruntime140*.dll"

[Icons]
Name: "{userprograms}\{#ProductName}"; Filename: "{app}\ZAP Radio.exe"; WorkingDir: "{app}"

[Code]
const
  RunKey = 'Software\Microsoft\Windows\CurrentVersion\Run';
  RadioValue = '{#ProductName}';

#include "visual-cpp-runtime.iss"

function InitializeSetup(): Boolean;
var
  ErrorCode: Integer;
begin
  Result := HasVisualCppRuntime(ExpandConstant('{sys}'));
  if Result then
    Exit;

  Log('Microsoft Visual C++ Redistributable x64 {#RequiredVisualCppVersion} or later is required.');
  Log('Official Microsoft download: {#VisualCppDownload}');
  if WizardSilent then
    Exit;

  if MsgBox(
    FmtMessage(CustomMessage('VisualCppRequired'), ['{#RequiredVisualCppVersion}', '{#VisualCppDownload}']),
    mbError, MB_YESNO) = IDYES then
  begin
    if not ShellExec(
      'open', '{#VisualCppDownload}', '', '', SW_SHOWNORMAL, ewNoWait, ErrorCode) then
      MsgBox(FmtMessage(CustomMessage('VisualCppOpenFailed'), ['{#VisualCppDownload}']), mbError, MB_OK);
  end;
end;

procedure CurUninstallStepChanged(Step: TUninstallStep);
var
  RegisteredCommand: String;
  InstalledCommand: String;
begin
  if Step = usPostUninstall then
  begin
    InstalledCommand := '"' + ExpandConstant('{app}\ZAP Radio.exe') + '" --background';
    if RegQueryStringValue(HKCU, RunKey, RadioValue, RegisteredCommand) then
      if CompareText(RegisteredCommand, InstalledCommand) = 0 then
        if not RegDeleteValue(HKCU, RunKey, RadioValue) then
          Log('Could not remove the ZAP Radio startup entry.');
  end;
end;
