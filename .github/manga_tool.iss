; manga_tool.iss
; Inno Setup script для MangaTool
; Документация: https://jrsoftware.org/ishelp/

#define AppName "Manga Tool"
#define AppVersion "1.0.0"
#define AppPublisher "MangaTool"
#define AppExeName "MangaTool.exe"
#define AppURL "https://github.com/YOUR_USERNAME/manga_tool"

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
; Установщик требует прав администратора (для записи в Program Files)
PrivilegesRequired=admin
OutputDir=dist
OutputBaseFilename=MangaTool-Setup
SetupIconFile=assets\icon.ico
Compression=lzma2/ultra64
SolidCompression=yes
WizardStyle=modern
; Минимальная версия Windows 10
MinVersion=10.0.17763
; Показывать прогресс при установке
ShowLanguageDialog=auto

[Languages]
Name: "russian"; MessagesFile: "compiler:Languages\Russian.isl"
Name: "english"; MessagesFile: "compiler:Default.isl"

[Tasks]
Name: "desktopicon"; Description: "{cm:CreateDesktopIcon}"; GroupDescription: "{cm:AdditionalIcons}"
; QuickLaunch removed — not supported on Windows 7+

[Files]
; Основной exe
Source: "dist\{#AppExeName}"; DestDir: "{app}"; Flags: ignoreversion

[Icons]
Name: "{group}\{#AppName}"; Filename: "{app}\{#AppExeName}"
Name: "{group}\{cm:UninstallProgram,{#AppName}}"; Filename: "{uninstallexe}"
Name: "{autodesktop}\{#AppName}"; Filename: "{app}\{#AppExeName}"; Tasks: desktopicon

[Messages]
; Сообщение показывается на странице готовности к установке
WizardReady=Готово к установке
ReadyLabel2b=Нажмите «Установить», чтобы продолжить установку {#AppName}.%n%n[!] Во время установки будет автоматически загружен браузер Chromium (~150 МБ).%nУбедитесь, что у вас есть подключение к интернету.

[CustomMessages]
russian.ChromiumWarning=Для работы приложения требуется браузер Chromium (~150 МБ).%nОн будет загружен автоматически во время установки.%n%nУбедитесь, что у вас есть подключение к интернету, и нажмите OK.
english.ChromiumWarning=Chromium browser (~150 MB) is required.%nIt will be downloaded automatically during installation.%n%nMake sure you have an internet connection, then click OK.

[Code]
procedure InitializeWizard();
begin
  // Показываем предупреждение сразу при открытии установщика
  MsgBox(CustomMessage('ChromiumWarning'), mbInformation, MB_OK);
end;

[Run]
; Скачиваем Chromium при установке
; {cmd} — системная консоль, /c — выполнить и закрыть
Filename: "{app}\{#AppExeName}"; Parameters: "--install-browser"; \
  StatusMsg: "Устанавливаем браузер Chromium (150MB, один раз)..."; \
  Flags: waituntilterminated runhidden

; Предложить запустить после установки
Filename: "{app}\{#AppExeName}"; \
  Description: "{cm:LaunchProgram,{#StringChange(AppName, '&', '&&')}}"; \
  Flags: nowait postinstall skipifsilent

[UninstallRun]
; При удалении — убираем Chromium
Filename: "cmd"; Parameters: "/c python -m playwright uninstall chromium"; \
  Flags: runhidden waituntilterminated
