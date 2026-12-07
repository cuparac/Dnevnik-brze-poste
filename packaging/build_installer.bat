@echo off
REM ============================================================================
REM  Dnevnik brze poste - Windows instalacija (Inno Setup 6)
REM  Pokretanje iz korena projekta, POSLE build_windows_<arch>.bat:
REM    packaging\build_installer.bat x86      (ili x64, arm64)
REM  Preduslov: Inno Setup 6 (https://jrsoftware.org/isdl.php) - koristi se samo pri pravljenju instalacije.
REM  Putanja do ISCC.exe se moze zadati:  set ISCC=C:\Putanja\do\ISCC.exe
REM  Rezultat:
REM    build\installer\DnevnikBrzePoste-<verzija>-windows-<arch>-setup.exe
REM ============================================================================
setlocal
cd /d "%~dp0\.."

set ARCH=%~1
if "%ARCH%"=="" set ARCH=x86
if not exist "build\dist-win-%ARCH%-instalacija\DnevnikBrzePoste\DnevnikBrzePoste.exe" (
  echo GRESKA: Nema build\dist-win-%ARCH%-instalacija\DnevnikBrzePoste\DnevnikBrzePoste.exe - prvo pokrenite packaging\build_windows_%ARCH%.bat
  exit /b 1
)

if not defined ISCC if exist "%ProgramFiles(x86)%\Inno Setup 6\ISCC.exe" set "ISCC=%ProgramFiles(x86)%\Inno Setup 6\ISCC.exe"
if not defined ISCC if exist "%ProgramFiles%\Inno Setup 6\ISCC.exe" set "ISCC=%ProgramFiles%\Inno Setup 6\ISCC.exe"
if not defined ISCC if exist "%LOCALAPPDATA%\Programs\Inno Setup 6\ISCC.exe" set "ISCC=%LOCALAPPDATA%\Programs\Inno Setup 6\ISCC.exe"
if not defined ISCC (
  echo GRESKA: Inno Setup 6 nije pronadjen. Instalirajte ga ili postavite ISCC=putanja\do\ISCC.exe
  exit /b 1
)

REM Verzija iz src\dnevnik\__init__.py (ako nije zadata spolja)
if not defined VERSION (
  for /f "usebackq delims=" %%V in (`build\venv-win-%ARCH%\Scripts\python.exe -c "import sys; sys.path.insert(0, 'src'); import dnevnik; print(dnevnik.__version__)"`) do set VERSION=%%V
)
if not defined VERSION (
  echo GRESKA: Verzija programa nije procitana.
  exit /b 1
)

echo === Inno Setup: instalacija %VERSION% za %ARCH% ===
"%ISCC%" /Q "/DAppVersion=%VERSION%" "/DArch=%ARCH%" packaging\DnevnikBrzePoste.iss
if errorlevel 1 (
  echo GRESKA: Instalacija nije napravljena.
  exit /b 1
)
echo.
echo GOTOVO. Instalacija: build\installer\DnevnikBrzePoste-%VERSION%-windows-%ARCH%-setup.exe
endlocal
