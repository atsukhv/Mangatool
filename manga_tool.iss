; manga_tool.iss

#define AppName "Manga Tool"
#define AppVersion "1.0.0"
#define AppPublisher "MangaTool"
#define AppExeName "MangaTool.exe"
#define AppURL "https://github.com/atsukhv/Mangatool"
#define ChromiumSrc "C:\Users\atsuk\AppData\Local\ms-playwright\chromium-1194\chrome-win"

[Setup]
AppId={{A1B2C3D4-E5F6-7890-ABCD-EF1234567890}
AppName={#AppName}
AppVersion={#AppVersion}
AppPublisher={#AppPublisher}
AppPublisherURL={#AppURL}
AppSupportURL={#AppURL}
AppUpdatesURL={#AppURL}
DefaultDirName={autopf}\{#AppName}
DefaultGroupName={#AppName}
AllowNoIcons=yes
PrivilegesRequired=admin
OutputDir=dist
OutputBaseFilename=MangaTool-Setup
SetupIconFile=assets\icon.ico
Compression=lzma2/ultra64
SolidCompression=yes
WizardStyle=modern
MinVersion=10.0.17763

[Languages]
Name: "russian"; MessagesFile: "compiler:Languages\Russian.isl"
Name: "english"; MessagesFile: "compiler:Default.isl"

[Tasks]
Name: "desktopicon"; Description: "{cm:CreateDesktopIcon}"; GroupDescription: "{cm:AdditionalIcons}"

[Files]
; Основной exe
Source: "dist\{#AppExeName}"; DestDir: "{app}"; Flags: ignoreversion

; Chromium упакован внутрь — интернет при установке не нужен
Source: "{#ChromiumSrc}\*"; DestDir: "{app}\chromium\chrome-win"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{group}\{#AppName}"; Filename: "{app}\{#AppExeName}"
Name: "{group}\{cm:UninstallProgram,{#AppName}}"; Filename: "{uninstallexe}"
Name: "{autodesktop}\{#AppName}"; Filename: "{app}\{#AppExeName}"; Tasks: desktopicon

[Registry]
; Playwright ищет браузеры в PLAYWRIGHT_BROWSERS_PATH
Root: HKCU; Subkey: "Environment"; ValueType: string; ValueName: "PLAYWRIGHT_BROWSERS_PATH"; ValueData: "{app}\chromium"; Flags: uninsdeletevalue

[Run]
Filename: "{app}\{#AppExeName}"; Description: "{cm:LaunchProgram,{#StringChange(AppName, '&', '&&')}}"; Flags: nowait postinstall skipifsilent

[UninstallRun]
Filename: "cmd"; Parameters: "/c rd /s /q ""{app}\chromium"""; RunOnceId: "RemoveChromium"; Flags: runhidden waituntilterminated
