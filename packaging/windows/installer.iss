; The installer of V4 Lighting for Windows, compiled by build.py, which passes Version, Numbers (four, for Windows), Dist, Out and Icon.
; It installs for the signed-in user only, so it asks for no administrator rights.
[Setup]
AppId={{25720D46-79BF-4E56-BA5D-CB7DC2E8E3E5}
AppName=V4 Lighting
AppVersion={#Version}
AppVerName=V4 Lighting {#Version}
AppPublisher=Arman Asgharpoor Golroudbari
AppPublisherURL=https://github.com/Armanasq/v4-lighting
AppSupportURL=https://github.com/Armanasq/v4-lighting/issues
AppUpdatesURL=https://github.com/Armanasq/v4-lighting/releases
AppCopyright=GPL-3.0-or-later
; What Windows shows for the installer's own file
VersionInfoVersion={#Numbers}
VersionInfoProductTextVersion={#Version}
VersionInfoDescription=V4 Lighting installer
UninstallDisplayName=V4 Lighting
SetupMutex=V4LightingSetup
DefaultDirName={localappdata}\Programs\V4 Lighting
DisableProgramGroupPage=yes
PrivilegesRequired=lowest
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
MinVersion=10.0.17763
LicenseFile=..\..\LICENSE
OutputDir={#Out}
OutputBaseFilename=v4-lighting-{#Version}-windows-x64-setup
SetupIconFile={#Icon}
UninstallDisplayIcon={app}\V4Lighting.exe
Compression=lzma2/max
SolidCompression=yes
WizardStyle=modern
; The app is asked to end by itself, which gives the lights back. Windows' own way would end it without that.
CloseApplications=no

[Tasks]
Name: signin; Description: "Light everything when I sign in"

[InstallDelete]
; Files that an earlier version had and this one has not must not stay, as the app loads what it finds.
Type: filesandordirs; Name: "{app}\_internal"

[Files]
Source: "{#Dist}\*"; DestDir: "{app}"; Flags: recursesubdirs createallsubdirs ignoreversion

[Icons]
Name: "{autoprograms}\V4 Lighting"; Filename: "{app}\V4Lighting.exe"

[Run]
Filename: "{app}\v4lighting-cli.exe"; Parameters: "--install"; Tasks: signin; Flags: runhidden
Filename: "{app}\V4Lighting.exe"; Description: "Open V4 Lighting"; Flags: nowait postinstall skipifsilent

[UninstallRun]
Filename: "{app}\v4lighting-cli.exe"; Parameters: "--uninstall"; Flags: runhidden; RunOnceId: "uninstall"

[Code]
// An older version would not know the settings that a newer one wrote, so it is installed over a newer one only if the user says so.
function InitializeSetup(): Boolean;
var Installed: String; Before, Now: Int64;
begin
  Result := True;
  if RegQueryStringValue(HKCU, 'Software\Microsoft\Windows\CurrentVersion\Uninstall\{25720D46-79BF-4E56-BA5D-CB7DC2E8E3E5}_is1', 'DisplayVersion', Installed)
     and StrToVersion(Installed, Before) and StrToVersion('{#Numbers}', Now) and (ComparePackedVersion(Before, Now) > 0) then
    Result := SuppressibleMsgBox('A newer version of V4 Lighting (' + Installed + ') is installed. Install the older version {#Version} over it?',
                                 mbConfirmation, MB_YESNO or MB_DEFBUTTON2, IDNO) = IDYES;
end;

function PrepareToInstall(var NeedsRestart: Boolean): String;
var Code: Integer;
begin
  Result := '';
  if FileExists(ExpandConstant('{app}\v4lighting-cli.exe')) then
    if Exec(ExpandConstant('{app}\v4lighting-cli.exe'), '--quit', '', SW_HIDE, ewWaitUntilTerminated, Code) and (Code <> 0) then
      Result := 'V4 Lighting did not end. Close it, then run the installer again.';
end;
