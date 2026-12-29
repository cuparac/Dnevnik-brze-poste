; ============================================================================
;  Dnevnik brze pošte — instalacija za Windows (Inno Setup 6.7)
;
;  Pravi instalacioni program od programa u folderu (onedir: DnevnikBrzePoste.exe + _internal), koji pravi
;  packaging\build_windows_*.bat u build\dist-win-<arch>-instalacija\DnevnikBrzePoste (FAZA 5b, od 1.1.2; ranije
;  je instalacija sadržala portable .exe od jednog fajla, koji se raspakivao pri svakom pokretanju):
;    iscc /DAppVersion=1.0.0 /DArch=x86 packaging\DnevnikBrzePoste.iss
;  Arch: x86 (radi i na 64-bitnom Windows-u), x64, arm64.
;  Rezultat: build\installer\DnevnikBrzePoste-<verzija>-windows-<arch>-setup.exe
;
;  - Instalira se za trenutnog korisnika, bez administratorskih prava (podrazumevano
;    %LOCALAPPDATA%\Programs\Dnevnik brze poste); u prvom koraku se može izabrati i „za sve korisnike“.
;  - Prečice: meni Start i (izbor, podrazumevano uključen) radna površina.
;    Pri ažuriranju u istom folderu postojeće prečice se ne diraju (vidi NeedsShortcut): Inno Setup bi ih obrisao i
;    napravio ponovo, pa bi Windows ikonicu na radnoj površini premestio na prvo slobodno mesto.
;  - Uklanjanje: Podešavanja → Aplikacije. Baza u %APPDATA%\DnevnikBrzePoste se NE briše.
;  - Ažuriranje iz programa pokreće novu instalaciju sa /SILENT; posle nje se program sam pokreće.
;  - Ako je program otvoren, instalacija i uklanjanje čekaju da se zatvori (program se ne zatvara nasilno:
;    pri zatvaranju čuva podatke i pravi rezervnu kopiju). Automatsko zatvaranje (Restart Manager) nije
;    radilo: program od jednog fajla ima dva procesa, a pomoćni nema prozor (provera vlasnika na v0.5.0).
;  - Pre kopiranja se briše stari folder _internal: biblioteke koje nova verzija više nema ne smeju da ostanu.
; ============================================================================

#ifndef AppVersion
  #error Zadajte verziju: /DAppVersion=x.y.z
#endif
#ifndef Arch
  #define Arch "x86"
#endif
#define Root AddBackslash(SourcePath) + ".."
#ifndef SourceDir
  #define SourceDir Root + "\build\dist-win-" + Arch + "-instalacija\DnevnikBrzePoste"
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
; Fajlovi programa u folderu nisu sažeti; instalacija ih sažima (veličina za preuzimanje ostaje slična).
Compression=lzma2
SolidCompression=yes
; Otvoren program se ne zatvara automatski (Restart Manager), već instalacija čeka da ga korisnik zatvori —
; vidi PrepareToInstall i InitializeUninstall ispod.
CloseApplications=no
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

[InstallDelete]
; Stara verzija programa u folderu: biblioteke se zamenjuju u celini (posle PrepareToInstall, kad program ne radi).
Type: filesandordirs; Name: "{app}\_internal"

[Files]
Source: "{#SourceDir}\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[UninstallDelete]
Type: filesandordirs; Name: "{app}\_internal"

[Icons]
Name: "{autoprograms}\{#AppName}"; Filename: "{app}\{#AppExe}"; Check: NeedsShortcut('{autoprograms}\{#AppName}.lnk')
Name: "{autodesktop}\{#AppName}"; Filename: "{app}\{#AppExe}"; Tasks: desktopicon; Check: NeedsShortcut('{autodesktop}\{#AppName}.lnk')

[Run]
; Pokretanje posle instalacije (i posle ažuriranja sa /SILENT). /BEZPOKRETANJA=1 ga preskače (provera na GitHub-u).
Filename: "{app}\{#AppExe}"; Description: "{cm:LaunchProgram,{#AppName}}"; Flags: nowait postinstall; Check: LaunchAfterInstall

[Code]
const
  WaitSilentSeconds = 60;  { ažuriranje iz programa: stara verzija se upravo zatvara (rezervna kopija) }

  UninstallKey = 'Software\Microsoft\Windows\CurrentVersion\Uninstall\{397EBEA3-928E-4D42-BF0E-1F36890D4634}_is1';

var
  SameFolder: Boolean;  { program je već instaliran u ovom folderu: postojeće prečice vode na pravo mesto }

{ Prečica se pravi pri prvoj instalaciji i kada se promeni folder. Pri ažuriranju postojeća ostaje netaknuta (i njeno
  mesto na radnoj površini), a tiho ažuriranje iz programa ne vraća ni onu koju je korisnik obrisao ili premestio.
  Zapis za uklanjanje se dopisuje na stari, pa uklanjanje programa i dalje briše prečice. }
function NeedsShortcut(const Link: String): Boolean;
begin
  Result := not SameFolder or (not WizardSilent and not FileExists(ExpandConstant(Link)));
end;

function LaunchAfterInstall: Boolean;
begin
  Result := ExpandConstant('{param:BEZPOKRETANJA|0}') <> '1';
end;

{ Da li radi program sa ove putanje (i oba procesa starije verzije od jednog fajla imaju istu putanju). Preko WMI-ja; ako
  provera ne uspe, smatra se da program ne radi (tada Windows sam javlja da je fajl u upotrebi). }
function IsProgramRunning(const ExePath: String): Boolean;
var
  Locator, Service, Processes, Item: Variant;
  I: Integer;
begin
  Result := False;
  try
    Locator := CreateOleObject('WbemScripting.SWbemLocator');
    Service := Locator.ConnectServer('.', 'root\CIMV2');
    Processes := Service.ExecQuery('SELECT ExecutablePath FROM Win32_Process WHERE Name = ''{#AppExe}''');
    for I := 0 to Processes.Count - 1 do
    begin
      Item := Processes.ItemIndex(I);
      if not VarIsNull(Item.ExecutablePath) then
        if CompareText(Item.ExecutablePath, ExePath) = 0 then
        begin
          Result := True;
          Exit;
        end;
    end;
  except
    Result := False;
  end;
end;

{ Čeka da se program zatvori: bez prozora (tiho ažuriranje) do WaitSilentSeconds, inače pita korisnika.
  Vraća True kada program više ne radi. }
function WaitUntilClosed(const ExePath: String; const Silent: Boolean): Boolean;
var
  Waited: Integer;
begin
  Waited := 0;
  while IsProgramRunning(ExePath) do
  begin
    if Silent then
    begin
      if Waited >= WaitSilentSeconds * 2 then
      begin
        Result := False;
        Exit;
      end;
      Sleep(500);
      Waited := Waited + 1;
    end
    else if MsgBox('Program {#AppName} je otvoren.' + #13#10#13#10 +
                   'Zatvorite ga (podaci se čuvaju pri zatvaranju), pa kliknite „U redu“.',
                   mbInformation, MB_OKCANCEL) = IDCANCEL then
    begin
      Result := False;
      Exit;
    end;
  end;
  Result := True;
end;

function PrepareToInstall(var NeedsRestart: Boolean): String;
var
  Previous: String;
begin
  SameFolder := RegQueryStringValue(HKA, UninstallKey, 'Inno Setup: App Path', Previous) and
                (CompareText(RemoveBackslashUnlessRoot(Previous), RemoveBackslashUnlessRoot(ExpandConstant('{app}'))) = 0);
  Result := '';
  if not WaitUntilClosed(ExpandConstant('{app}\{#AppExe}'), WizardSilent) then
    Result := 'Program {#AppName} je i dalje otvoren. Zatvorite ga i pokrenite instalaciju ponovo.';
end;

function InitializeUninstall: Boolean;
begin
  Result := WaitUntilClosed(ExpandConstant('{app}\{#AppExe}'), UninstallSilent);
  if not Result and not UninstallSilent then
    MsgBox('Uklanjanje je prekinuto: program {#AppName} je otvoren.', mbInformation, MB_OK);
end;
