; Inno Setup — membuat Mahakarya3D-Setup.exe dari hasil PyInstaller (dist\Mahakarya3D)
#define AppName "Mahakarya3D"
#define AppVersion "1.1.0"
#define AppExe "Mahakarya3D.exe"

[Setup]
AppId={{6F0B7C54-2D1E-4B8A-9C33-5A7E1D9F4B21}
AppName={#AppName}
AppVersion={#AppVersion}
AppPublisher=Faqih472
DefaultDirName={autopf}\{#AppName}
DefaultGroupName={#AppName}
DisableProgramGroupPage=yes
PrivilegesRequired=lowest
OutputDir=..\dist-installer
OutputBaseFilename=Mahakarya3D-Setup
SetupIconFile=..\assets\icon.ico
UninstallDisplayIcon={app}\{#AppExe}
Compression=lzma2
SolidCompression=yes
WizardStyle=modern
ArchitecturesInstallIn64BitMode=x64compatible

[Languages]
Name: "indonesian"; MessagesFile: "compiler:Languages\Indonesian.isl"
Name: "english"; MessagesFile: "compiler:Default.isl"

[Tasks]
Name: "desktopicon"; Description: "Buat ikon di Desktop"; Flags: unchecked

[Files]
Source: "..\dist\Mahakarya3D\*"; DestDir: "{app}"; Flags: recursesubdirs createallsubdirs ignoreversion
#ifexist "..\credentials.json"
Source: "..\credentials.json"; DestDir: "{app}"; Flags: ignoreversion
#endif

[Icons]
Name: "{autoprograms}\{#AppName}"; Filename: "{app}\{#AppExe}"
Name: "{autodesktop}\{#AppName}"; Filename: "{app}\{#AppExe}"; Tasks: desktopicon

[Run]
Filename: "{app}\{#AppExe}"; Description: "Jalankan {#AppName}"; Flags: nowait postinstall skipifsilent
