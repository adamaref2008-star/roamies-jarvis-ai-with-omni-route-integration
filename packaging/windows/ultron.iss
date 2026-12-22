; Built by CI:  ISCC /DAppVersion=1.0.0 /DStage=<folder with uv.exe and payload\> ultron.iss
[Setup]
AppId={{8C1F6B52-2C8B-4E2B-9C53-5E0A8B7E4D11}
AppName=Ultron
AppVersion={#AppVersion}
DefaultDirName={localappdata}\Programs\Ultron
DefaultGroupName=Ultron
PrivilegesRequired=lowest
DisableProgramGroupPage=yes
OutputBaseFilename=Ultron-Setup-Windows
SetupIconFile={#Stage}\ultron.ico
UninstallDisplayIcon={app}\ultron.ico
Compression=lzma2
SolidCompression=yes
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible

[Files]
Source: "{#Stage}\*"; DestDir: "{app}"; Flags: recursesubdirs ignoreversion

[Tasks]
Name: desktopicon; Description: "Put an Ultron icon on the desktop"

[Icons]
Name: "{group}\Ultron"; Filename: "{app}\uv.exe"; Parameters: "run --no-project --python 3.12 ""{app}\bootstrap.py"" --payload ""{app}\payload"" --uv ""{app}\uv.exe"""; IconFilename: "{app}\ultron.ico"; Flags: runminimized
Name: "{autodesktop}\Ultron"; Filename: "{app}\uv.exe"; Parameters: "run --no-project --python 3.12 ""{app}\bootstrap.py"" --payload ""{app}\payload"" --uv ""{app}\uv.exe"""; IconFilename: "{app}\ultron.ico"; Flags: runminimized; Tasks: desktopicon
Name: "{group}\Repair Ultron"; Filename: "{app}\uv.exe"; Parameters: "run --no-project --python 3.12 ""{app}\bootstrap.py"" --payload ""{app}\payload"" --uv ""{app}\uv.exe"" --repair"; IconFilename: "{app}\ultron.ico"

[Run]
Filename: "{app}\uv.exe"; Parameters: "run --no-project --python 3.12 ""{app}\bootstrap.py"" --payload ""{app}\payload"" --uv ""{app}\uv.exe"" --setup-only"; StatusMsg: "Downloading what Ultron needs (several minutes)..."
Filename: "{app}\uv.exe"; Parameters: "run --no-project --python 3.12 ""{app}\bootstrap.py"" --payload ""{app}\payload"" --uv ""{app}\uv.exe"""; Description: "Start Ultron"; Flags: postinstall nowait runminimized skipifsilent
