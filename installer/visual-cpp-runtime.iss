#define RequiredVisualCppVersion "14.44.35211.0"
#define VisualCppDownload "https://aka.ms/vc14/vc_redist.x64.exe"

function VisualCppFileIsCompatible(const Path: String; const Minimum: Int64): Boolean;
var
  Version: Int64;
begin
  Result := GetPackedVersion(Path, Version) and
    (ComparePackedVersion(Version, Minimum) >= 0);
end;

function HasVisualCppRuntime(const SystemDirectory: String): Boolean;
var
  Minimum: Int64;
  Directory: String;
begin
  Result := False;
  if not StrToVersion('{#RequiredVisualCppVersion}', Minimum) then
    Exit;

  Directory := AddBackslash(SystemDirectory);
  Result :=
    VisualCppFileIsCompatible(Directory + 'msvcp140.dll', Minimum) and
    VisualCppFileIsCompatible(Directory + 'msvcp140_1.dll', Minimum) and
    VisualCppFileIsCompatible(Directory + 'msvcp140_2.dll', Minimum) and
    VisualCppFileIsCompatible(Directory + 'vcruntime140.dll', Minimum) and
    VisualCppFileIsCompatible(Directory + 'vcruntime140_1.dll', Minimum);
end;
