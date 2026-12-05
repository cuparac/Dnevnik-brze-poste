; Inno Setup 6 skripta - instaler za Dnevnik brze pošte (Windows x86 i x64).
; Poziva je packaging\build_windows_x86.bat / build_windows_x64.bat:
;   ISCC.exe /DArch=x86 /DAppVersion=0.0.1 packaging\installer.iss

#ifndef Arch
  #define Arch "x86"
#endif
#ifndef AppVersion
  #define AppVersion "0.0.0"
#endif
#define AppName "Dnevnik brze pošte"
#define AppExe "DnevnikBrzePoste.exe"
#define SourceDir "..\build\dist-win-" + Arch + "\DnevnikBrzePoste"

[Setup]
AppId={{7C1E4B52-9D0A-4C1B-8E54-2B7F5A6D3E11}
AppName={#AppName}
AppVersion={#AppVersion}
AppPublisher={#AppName}
DefaultDirName={autopf}\Dnevnik brze poste
DefaultGroupName={#AppName}
UninstallDisplayIcon={app}\{#AppExe}
OutputDir=..\build\installer
OutputBaseFilename=DnevnikBrzePoste-{#AppVersion}-{#Arch}-setup
Compression=lzma2
SolidCompression=yes
WizardStyle=modern
; Instalacija bez administratorskih prava je moguća (korisnik bira u dijalogu).
PrivilegesRequired=lowest
PrivilegesRequiredOverridesAllowed=dialog
MinVersion=10.0
#if Arch == "x64"
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
#else
; 32-bitni program radi na 32-bitnom i na 64-bitnom Windows-u.
ArchitecturesAllowed=x86compatible
#endif

[Languages]
Name: "english"; MessagesFile: "compiler:Default.isl"

[Tasks]
Name: "desktopicon"; Description: "Prečica na radnoj površini"; GroupDescription: "Prečice:"

[Files]
Source: "{#SourceDir}\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{group}\{#AppName}"; Filename: "{app}\{#AppExe}"
; Samo za FAZU 0 (tehnička provera); uklanja se iz produkcionog instalera.
Name: "{group}\{#AppName} - tehnička provera (FAZA 0)"; Filename: "{app}\{#AppExe}"; Parameters: "--dijagnostika ""{userdocs}\DnevnikBrzePoste-dijagnostika"""
Name: "{group}\Deinstaliraj {#AppName}"; Filename: "{uninstallexe}"
Name: "{autodesktop}\{#AppName}"; Filename: "{app}\{#AppExe}"; Tasks: desktopicon

[Run]
Filename: "{app}\{#AppExe}"; Description: "Pokreni {#AppName}"; Flags: nowait postinstall skipifsilent

; Napomena: deinstalacija NE briše bazu (%APPDATA%\DnevnikBrzePoste) - podaci korisnika ostaju.
