; Muse PC Terminal Bridge — Inno Setup script
; Build: ISCC.exe installer\muse-pc-terminal-bridge.iss
; Output: dist\MusePCTerminalBridge-Setup-2.14.0.exe

#define MyAppName "Muse PC Terminal Bridge"
#define MyAppVersion "2.14.0"
#define MyAppPublisher "Muse PC Terminal Bridge contributors"

[Setup]
AppId={{8F3A2C41-7B6D-4E9A-A1C5-2D4F6B8E0A11}
AppName={#MyAppName}
AppVersion={#MyAppVersion}
AppPublisher={#MyAppPublisher}
DefaultDirName=D:\Muse\projects\muse-pc-terminal-bridge
DisableProgramGroupPage=yes
PrivilegesRequired=lowest
OutputDir=..\dist
OutputBaseFilename=MusePCTerminalBridge-Setup-{#MyAppVersion}
Compression=lzma2
SolidCompression=yes
WizardStyle=modern
UninstallDisplayName={#MyAppName}

[Tasks]
Name: "startup"; Description: "Start with Windows (after login)"; GroupDescription: "Additional options:"
Name: "desktopicon"; Description: "Create a desktop shortcut"; GroupDescription: "Additional options:"; Flags: unchecked

[Dirs]
Name: "{app}\data"
Name: "{app}\cmd\queue"
Name: "{app}\cmd\results"
Name: "{app}\logs"
Name: "{app}\workspace"

[Files]
Source: "..\README.md"; DestDir: "{app}"; Flags: ignoreversion
Source: "..\ARCHITECTURE.md"; DestDir: "{app}"; Flags: ignoreversion
Source: "..\CHANGELOG.md"; DestDir: "{app}"; Flags: ignoreversion
Source: "..\Install.bat"; DestDir: "{app}"; Flags: ignoreversion
Source: "..\src\*"; DestDir: "{app}\src"; Flags: ignoreversion recursesubdirs createallsubdirs
Source: "..\assets\*"; DestDir: "{app}\assets"; Flags: ignoreversion recursesubdirs createallsubdirs
Source: "..\scripts\*"; DestDir: "{app}\scripts"; Flags: ignoreversion recursesubdirs createallsubdirs
Source: "..\tests\*"; DestDir: "{app}\tests"; Flags: ignoreversion recursesubdirs createallsubdirs
Source: "..\docs\*"; DestDir: "{app}\docs"; Flags: ignoreversion recursesubdirs createallsubdirs skipifsourcedoesntexist
Source: "..\installer\*"; DestDir: "{app}\installer"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{userprograms}\Muse PC Terminal Bridge"; Filename: "{sys}\wscript.exe"; Parameters: """{app}\scripts\run-bridge.vbs"""; WorkingDir: "{app}"; HotKey: "ctrl+shift+o"
Name: "{userdesktop}\Muse PC Terminal Bridge"; Filename: "{sys}\wscript.exe"; Parameters: """{app}\scripts\run-bridge.vbs"""; WorkingDir: "{app}"; HotKey: "ctrl+shift+o"
Name: "{userstartup}\Muse PC Terminal Bridge"; Filename: "{sys}\wscript.exe"; Parameters: """{app}\scripts\run-bridge.vbs"" --background"; WorkingDir: "{app}"; Tasks: startup

[Run]
Filename: "{app}\scripts\setup-pin.bat"; Description: "Set up your PIN (first install only)"; Flags: postinstall skipifsilent unchecked
Filename: "{sys}\wscript.exe"; Parameters: """{app}\scripts\run-bridge.vbs"""; Description: "Launch Muse PC Terminal Bridge"; Flags: postinstall skipifsilent nowait

[UninstallDelete]
Type: filesandordirs; Name: "{app}\src\__pycache__"
Type: filesandordirs; Name: "{app}\tests\__pycache__"
; data\, cmd\, logs\, workspace\ are intentionally kept on uninstall.
