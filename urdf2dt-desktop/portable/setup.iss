; Windows setup program (Inno Setup 6). Run by make_installers.py, which passes the /D values.
; Installs for the current user, so it asks for no administrator password.
[Setup]
AppId={{6B1E0C52-6C5B-4B0B-9C0C-8E5C3B1D2D74}
AppName=URDF2DT
AppVersion={#AppVersion}
AppPublisher=URDF2DT project
AppPublisherURL=https://github.com/Abdelrahman-288/URDF2DT
DefaultDirName={autopf}\URDF2DT
DisableProgramGroupPage=yes
PrivilegesRequired=lowest
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
LicenseFile={#Root}\LICENSE
SetupIconFile={#Icon}
UninstallDisplayIcon={app}\URDF2DT.exe
OutputDir={#Out}
OutputBaseFilename={#OutName}
Compression=lzma2/max
SolidCompression=yes
WizardStyle=modern
ChangesAssociations=yes
CloseApplications=yes

[Tasks]
Name: "urdf"; Description: "Open .urdf files with URDF2DT when I double-click them"
Name: "desktopicon"; Description: "Put a shortcut on the desktop"; Flags: unchecked

[InstallDelete]
; an update must not leave files of the old version behind
Type: filesandordirs; Name: "{app}\_internal"

[Files]
Source: "{#Folder}\*"; DestDir: "{app}"; Flags: recursesubdirs createallsubdirs ignoreversion

[Icons]
Name: "{autoprograms}\URDF2DT"; Filename: "{app}\URDF2DT.exe"
Name: "{autodesktop}\URDF2DT"; Filename: "{app}\URDF2DT.exe"; Tasks: desktopicon

[Registry]
Root: HKA; Subkey: "Software\Classes\URDF2DT.Robot"; ValueType: string; ValueData: "Robot description"; Flags: uninsdeletekey
Root: HKA; Subkey: "Software\Classes\URDF2DT.Robot\DefaultIcon"; ValueType: string; ValueData: "{app}\URDF2DT.exe,0"
Root: HKA; Subkey: "Software\Classes\URDF2DT.Robot\shell\open\command"; ValueType: string; ValueData: """{app}\URDF2DT.exe"" ""%1"""
Root: HKA; Subkey: "Software\Classes\.urdf\OpenWithProgids"; ValueType: string; ValueName: "URDF2DT.Robot"; ValueData: ""; Flags: uninsdeletevalue
Root: HKA; Subkey: "Software\Classes\.xacro\OpenWithProgids"; ValueType: string; ValueName: "URDF2DT.Robot"; ValueData: ""; Flags: uninsdeletevalue
Root: HKA; Subkey: "Software\Classes\.urdf"; ValueType: string; ValueData: "URDF2DT.Robot"; Flags: uninsdeletevalue; Tasks: urdf

[Run]
Filename: "{app}\URDF2DT.exe"; Description: "Start URDF2DT"; Flags: nowait postinstall skipifsilent
