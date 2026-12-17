; Independent preview, coexistence with the previous Python installer.
[Setup]
AppId={{40ADDFF7-B071-48E3-9C3D-47682C359320}
AppName=ProbRAW (Rust)
AppVersion={#AppVersion}
AppPublisher=Probatia Forensics SL
AppPublisherURL=https://probatia.com
DefaultDirName={localappdata}\Programs\ProbRAW Rust
DefaultGroupName=ProbRAW (Rust)
DisableProgramGroupPage=yes
LicenseFile={#AppBuildDir}\docs\LICENSE
OutputDir={#OutputDir}
OutputBaseFilename={#OutputBase}
Compression=lzma2
SolidCompression=yes
WizardStyle=modern
SetupIconFile={#AppBuildDir}\docs\probraw-icon.ico
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
PrivilegesRequired=lowest
UninstallDisplayIcon={app}\probraw-ui.exe
CloseApplications=no

[Languages]
Name: "spanish"; MessagesFile: "compiler:Languages\Spanish.isl"
Name: "english"; MessagesFile: "compiler:Default.isl"

[Tasks]
Name: "desktopicon"; Description: "{cm:CreateDesktopIcon}"; GroupDescription: "{cm:AdditionalIcons}"; Flags: unchecked

[Files]
Source: "{#AppBuildDir}\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{group}\ProbRAW"; Filename: "{app}\probraw-ui.exe"; WorkingDir: "{app}"
Name: "{group}\ProbRAW CLI"; Filename: "{cmd}"; Parameters: "/K .\probraw.exe --help"; WorkingDir: "{app}"; IconFilename: "{app}\probraw-ui.exe"
Name: "{group}\ProbRAW check-tools"; Filename: "{cmd}"; Parameters: "/K .\probraw.exe check-tools"; WorkingDir: "{app}"; IconFilename: "{app}\probraw-ui.exe"
Name: "{group}\{cm:UninstallProgram,ProbRAW (Rust)}"; Filename: "{uninstallexe}"
Name: "{autodesktop}\ProbRAW (Rust)"; Filename: "{app}\probraw-ui.exe"; WorkingDir: "{app}"; Tasks: desktopicon
