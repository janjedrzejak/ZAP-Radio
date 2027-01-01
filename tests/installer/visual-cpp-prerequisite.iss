[Setup]
AppName=ZAP Radio Visual C++ prerequisite rehearsal
AppVersion=1.0
DefaultDirName={tmp}\ZapVisualCppRehearsal
CreateAppDir=no
Uninstallable=no
PrivilegesRequired=lowest
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
OutputDir={#TestOutput}
OutputBaseFilename=visual-cpp-prerequisite

[Code]
#include "..\..\installer\visual-cpp-runtime.iss"

function InitializeSetup(): Boolean;
var
  Minimum: Int64;
begin
  if HasVisualCppRuntime(ExpandConstant('{tmp}\absent-runtime')) then
    RaiseException('A directory without a runtime passed the check.');
  if not StrToVersion('{#RequiredVisualCppVersion}', Minimum) then
    RaiseException('Invalid minimum version in the prerequisite.');
  if VisualCppFileIsCompatible(ExpandConstant('{sys}\kernel32.dll'), Minimum) then
    RaiseException('A DLL with a lower version passed the check.');
  if not HasVisualCppRuntime(ExpandConstant('{sys}')) then
    RaiseException('The Windows runner should have the required x64 runtime.');

  Log('Visual C++ prerequisite accepted the system runtime and rejected absent and older files.');
  Result := False;
end;
