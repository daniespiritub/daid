#define AppName "DaniVex Mobilador"
#define AppVersion "0.0.0.1"
#define AppPublisher "DANIVEX"

[Setup]
AppId={{D1E6465D-FA61-4FD5-80D7-DA11E0000001}
AppName={#AppName}
AppVersion={#AppVersion}
AppPublisher={#AppPublisher}
DefaultDirName={autopf}\DaniVex Mobilador
DefaultGroupName=DaniVex Mobilador
OutputDir=Output
OutputBaseFilename=DaniVex-Mobilador-Setup
Compression=lzma2
SolidCompression=yes
WizardStyle=modern
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
MinVersion=6.1sp1
CloseApplications=yes
UninstallDisplayIcon={app}\DaniVex Mobilador.exe

[Languages]
Name: "spanish"; MessagesFile: "compiler:Languages\Spanish.isl"

[Files]
Source: "..\..\dist\legacy\DANIVEX Mobilador Legacy\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs; Check: IsLegacyWindows
Source: "..\..\dist\modern\DANIVEX Mobilador Modern\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs; Check: IsModernWindows
Source: "..\..\dist\legacy\DANIVEX Mobilador Legacy\DANIVEX Mobilador Legacy.exe"; DestDir: "{app}"; DestName: "DaniVex Mobilador.exe"; Flags: ignoreversion; Check: IsLegacyWindows
Source: "..\..\dist\modern\DANIVEX Mobilador Modern\DANIVEX Mobilador Modern.exe"; DestDir: "{app}"; DestName: "DaniVex Mobilador.exe"; Flags: ignoreversion; Check: IsModernWindows

[Icons]
Name: "{autoprograms}\DaniVex Mobilador"; Filename: "{app}\DaniVex Mobilador.exe"; WorkingDir: "{app}"
Name: "{autodesktop}\DaniVex Mobilador"; Filename: "{app}\DaniVex Mobilador.exe"; WorkingDir: "{app}"; Tasks: desktopicon

[Tasks]
Name: "desktopicon"; Description: "Crear acceso directo en el escritorio"; GroupDescription: "Accesos directos:"; Flags: unchecked

[Run]
Filename: "{app}\DaniVex Mobilador.exe"; Description: "Abrir DaniVex Mobilador"; Flags: nowait postinstall skipifsilent

[Code]
function IsLegacyWindows: Boolean;
var
  Version: TWindowsVersion;
begin
  GetWindowsVersionEx(Version);
  Result := (Version.Major = 6) and
    ((Version.Minor = 1) or (Version.Minor = 2) or (Version.Minor = 3));
end;

function IsModernWindows: Boolean;
var
  Version: TWindowsVersion;
begin
  GetWindowsVersionEx(Version);
  Result := Version.Major >= 10;
end;

function InitializeSetup: Boolean;
var
  Version: TWindowsVersion;
begin
  GetWindowsVersionEx(Version);

  if not IsX64Compatible then
  begin
    SuppressibleMsgBox(
      'DaniVex Mobilador requiere Windows de 64 bits.',
      mbCriticalError, MB_OK, IDOK);
    Result := False;
    Exit;
  end;

  if not (IsLegacyWindows or IsModernWindows) then
  begin
    SuppressibleMsgBox(
      'Sistema no compatible. Usa Windows 7 SP1, 8, 8.1, 10 u 11.',
      mbCriticalError, MB_OK, IDOK);
    Result := False;
    Exit;
  end;

  if IsLegacyWindows then
    Log('DaniVex Mobilador: se instalará la edición Legacy.')
  else
    Log('DaniVex Mobilador: se instalará la edición Modern.');

  Result := True;
end;
