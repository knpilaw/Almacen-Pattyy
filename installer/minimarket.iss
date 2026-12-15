; =============================================================================
; Instalador Inno Setup para Minimarket Patty (Windows 10 / 11)
; Requiere haber compilado previamente con:
;   .\.venv\Scripts\pyinstaller minimarket.spec --noconfirm
; Opcional: descargar MicrosoftEdgeWebview2Setup.exe (Evergreen Bootstrapper)
; en installer\MicrosoftEdgeWebview2Setup.exe para instalar WebView2 si falta.
; =============================================================================

#define MyAppName "Minimarket PATTY"
#define MyAppVersion "1.0.0"
#define MyAppPublisher "Minimarket PATTY - Grupo 7 UTEM"
#define MyAppExeName "MinimarketPatty.exe"

[Setup]
AppId={{B4E8A7A1-9E3A-4E6D-9B7C-6F3B12E84A21}
AppName={#MyAppName}
AppVersion={#MyAppVersion}
AppPublisher={#MyAppPublisher}
DefaultDirName={autopf}\MinimarketPatty
DefaultGroupName={#MyAppName}
DisableProgramGroupPage=yes
OutputDir=Output
OutputBaseFilename=MinimarketPatty_Setup_{#MyAppVersion}
SetupIconFile=..\assets\icon.ico
Compression=lzma2/normal
SolidCompression=yes
WizardStyle=modern
PrivilegesRequired=lowest
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible

[Languages]
Name: "spanish"; MessagesFile: "compiler:Languages\Spanish.isl"

[Tasks]
Name: "desktopicon"; Description: "Crear acceso directo en el Escritorio"; GroupDescription: "Accesos directos:"

[Files]
Source: "..\dist\MinimarketPatty\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs
; Si incluyes el bootstrapper de WebView2 junto a este .iss, descomenta la línea siguiente:
; Source: "MicrosoftEdgeWebview2Setup.exe"; DestDir: "{tmp}"; Flags: deleteafterinstall; Check: NeedsWebView2

[Icons]
Name: "{group}\{#MyAppName}"; Filename: "{app}\{#MyAppExeName}"; IconFilename: "{app}\{#MyAppExeName}"
Name: "{autodesktop}\{#MyAppName}"; Filename: "{app}\{#MyAppExeName}"; IconFilename: "{app}\{#MyAppExeName}"; Tasks: desktopicon

[Run]
; Si incluiste MicrosoftEdgeWebview2Setup.exe arriba, descomenta también esta línea:
; Filename: "{tmp}\MicrosoftEdgeWebview2Setup.exe"; Parameters: "/silent /install"; StatusMsg: "Instalando Microsoft Edge WebView2 Runtime..."; Check: NeedsWebView2; Flags: waituntilterminated
Filename: "{app}\{#MyAppExeName}"; Description: "Iniciar {#MyAppName}"; Flags: nowait postinstall skipifsilent

[Code]
function NeedsWebView2(): Boolean;
var
  Version: String;
begin
  Result := True;
  if RegQueryStringValue(HKLM, 'SOFTWARE\WOW6432Node\Microsoft\EdgeUpdate\Clients\{F3017226-FE2A-4295-8BDF-00C3A9A7E4C5}', 'pv', Version) and (Version <> '') then
    Result := False
  else if RegQueryStringValue(HKCU, 'Software\Microsoft\EdgeUpdate\Clients\{F3017226-FE2A-4295-8BDF-00C3A9A7E4C5}', 'pv', Version) and (Version <> '') then
    Result := False;
end;
