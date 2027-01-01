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

[Icons]
Name: "{userprograms}\{#ProductName}"; Filename: "{app}\ZAP Radio.exe"; WorkingDir: "{app}"

[Code]
const
  RunKey = 'Software\Microsoft\Windows\CurrentVersion\Run';
  RadioValue = '{#ProductName}';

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
