; ============================================================================
;  Dnevnik brze pošte — instalacija za Windows (Inno Setup 6.7)
;
;  Pravi instalacioni program od već napravljenog portable .exe (packaging\build_windows_*.bat):
;    iscc /DAppVersion=1.0.0 /DArch=x86 packaging\DnevnikBrzePoste.iss
;  Arch: x86 (radi i na 64-bitnom Windows-u), x64, arm64.
;  Rezultat: build\installer\DnevnikBrzePoste-<verzija>-windows-<arch>-setup.exe
;
;  - Instalira se za trenutnog korisnika, bez administratorskih prava (podrazumevano
;    %LOCALAPPDATA%\Programs\Dnevnik brze poste); u prvom koraku se može izabrati i „za sve korisnike“.
;  - Prečice: meni Start i (izbor, podrazumevano uključen) radna površina.
;  - Uklanjanje: Podešavanja → Aplikacije. Baza u %APPDATA%\DnevnikBrzePoste se NE briše.
;  - Ažuriranje iz programa pokreće novu instalaciju sa /SILENT; posle nje se program sam pokreće.
; ============================================================================

#ifndef AppVersion
  #error Zadajte verziju: /DAppVersion=x.y.z
#endif
#ifndef Arch
  #define Arch "x86"
#endif
#define Root AddBackslash(SourcePath) + ".."
#ifndef SourceExe
  #define SourceExe Root + "\build\dist-win-" + Arch + "\DnevnikBrzePoste.exe"
#endif
#define AppName "Dnevnik brze pošte"
#define AppExe "DnevnikBrzePoste.exe"

[Setup]
; AppId se nikad ne menja: po njemu Windows prepoznaje da je nova verzija ista aplikacija.
AppId={{397EBEA3-928E-4D42-BF0E-1F36890D4634}
AppName={#AppName}
AppVersion={#AppVersion}
AppVerName={#AppName} {#AppVersion}
AppPublisher=Milan Janković
AppCopyright=© 2026 Milan Janković. Sva prava zadržana.
AppPublisherURL=https://github.com/cuparac/Dnevnik-brze-poste
AppSupportURL=https://github.com/cuparac/Dnevnik-brze-poste
AppUpdatesURL=https://github.com/cuparac/Dnevnik-brze-poste/releases
VersionInfoVersion={#AppVersion}
VersionInfoProductName={#AppName}
VersionInfoDescription={#AppName} — instalacija
DefaultDirName={autopf}\Dnevnik brze poste
DisableProgramGroupPage=yes
DisableWelcomePage=no
PrivilegesRequired=lowest
PrivilegesRequiredOverridesAllowed=dialog commandline
UninstallDisplayName={#AppName}
UninstallDisplayIcon={app}\{#AppExe}
SetupIconFile={#Root}\packaging\icons\DnevnikBrzePoste.ico
WizardStyle=modern
; Program je već sažet (PyInstaller), dodatno sažimanje malo smanjuje veličinu.
Compression=lzma2
SolidCompression=yes
; Program koji radi se zatvara pre zamene fajlova (Windows Restart Manager).
CloseApplications=yes
RestartApplications=no
OutputDir={#Root}\build\installer
OutputBaseFilename=DnevnikBrzePoste-{#AppVersion}-windows-{#Arch}-setup
#if Arch == "x64"
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
#elif Arch == "arm64"
ArchitecturesAllowed=arm64
ArchitecturesInstallIn64BitMode=arm64
#elif Arch != "x86"
  #error Arch mora biti x86, x64 ili arm64
#endif

[Languages]
; Srpski (latinica), prevod iz zajednice Inno Setup-a (jrsoftware.org/files/istrans/), čuva se u projektu.
Name: "sr"; MessagesFile: "inno\SerbianLatin.isl"

[Tasks]
Name: "desktopicon"; Description: "{cm:CreateDesktopIcon}"; GroupDescription: "{cm:AdditionalIcons}"

[Files]
Source: "{#SourceExe}"; DestDir: "{app}"; DestName: "{#AppExe}"; Flags: ignoreversion

[Icons]
Name: "{autoprograms}\{#AppName}"; Filename: "{app}\{#AppExe}"
Name: "{autodesktop}\{#AppName}"; Filename: "{app}\{#AppExe}"; Tasks: desktopicon

[Run]
; Pokretanje posle instalacije (i posle ažuriranja sa /SILENT). /BEZPOKRETANJA=1 ga preskače (provera na GitHub-u).
Filename: "{app}\{#AppExe}"; Description: "{cm:LaunchProgram,{#AppName}}"; Flags: nowait postinstall; Check: LaunchAfterInstall

[Code]
function LaunchAfterInstall: Boolean;
begin
  Result := ExpandConstant('{param:BEZPOKRETANJA|0}') <> '1';
end;
