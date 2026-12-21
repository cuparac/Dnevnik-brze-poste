@echo off
REM ============================================================================
REM  Dnevnik brze poste - Windows build (ARM64)
REM  Pokretanje iz korena projekta:  packaging\build_windows_arm64.bat
REM  Preduslovi:
REM    - Python 3.15 za Windows, ARM64 verzija (python.org, "Windows installer (ARM64)")
REM      sa "py launcher"-om (podrazumevano se instalira).
REM  Rezultat:
REM    build\dist-win-arm64\DnevnikBrzePoste.exe   (jedan portable fajl, bez instalacije)
REM    build\dist-win-arm64-instalacija\DnevnikBrzePoste\   (program u folderu, za packaging\build_installer.bat)
REM  Podrazumevano: testovi, pa programi. GitHub ih radi istovremeno na dve masine:
REM    set DNEVNIK_BUILD=testovi   samo testovi
REM    set DNEVNIK_BUILD=program   samo programi (testove tada pokrece drugi posao)
REM ============================================================================
setlocal
if not defined DNEVNIK_BUILD set DNEVNIK_BUILD=sve
if not "%DNEVNIK_BUILD%"=="sve" if not "%DNEVNIK_BUILD%"=="testovi" if not "%DNEVNIK_BUILD%"=="program" (
  echo GRESKA: DNEVNIK_BUILD moze biti samo testovi ili program ^(sada: %DNEVNIK_BUILD%^).
  exit /b 1
)
cd /d "%~dp0\.."

REM Python se bira preko "py" launcher-a; ako on ne postoji, pre pokretanja zadati putanju:
REM   set BASE_PYTHON=C:\Putanja\do\Python315-arm64\python.exe
if not defined BASE_PYTHON set BASE_PYTHON=py -3.15-arm64

%BASE_PYTHON% -c "import sys,sysconfig; assert sys.version_info[:2]==(3,15) and sysconfig.get_platform()=='win-arm64'; print('Python', sys.version)"
if errorlevel 1 (
  echo GRESKA: Nije pronadjen ARM64 Python 3.15 ^(%BASE_PYTHON%^).
  echo Instalirajte "Windows installer ^(ARM64^)" sa python.org ili postavite BASE_PYTHON.
  exit /b 1
)

if not exist build\venv-win-arm64 (
  %BASE_PYTHON% -m venv build\venv-win-arm64 || exit /b 1
)
set PY=build\venv-win-arm64\Scripts\python.exe
%PY% -m pip install --upgrade pip || exit /b 1
%PY% -m pip install -r requirements-dev.txt || exit /b 1

if "%DNEVNIK_BUILD%"=="program" goto programi

echo.
echo === Automatski testovi ===
%PY% -m pytest -q -p no:cacheprovider
if errorlevel 1 (
  echo GRESKA: Testovi nisu prosli. Build se prekida.
  exit /b 1
)
if "%DNEVNIK_BUILD%"=="testovi" exit /b 0

:programi

echo.
echo === PyInstaller build ===
%PY% -m PyInstaller --noconfirm --clean --distpath build\dist-win-arm64 --workpath build\work-win-arm64 packaging\DnevnikBrzePoste.spec
if errorlevel 1 exit /b 1

echo.
echo === PyInstaller build: program u folderu (za instalaciju) ===
set DNEVNIK_PAKOVANJE=folder
%PY% -m PyInstaller --noconfirm --clean --distpath build\dist-win-arm64-instalacija --workpath build\work-win-arm64-instalacija packaging\DnevnikBrzePoste.spec
set RC=%ERRORLEVEL%
set DNEVNIK_PAKOVANJE=
if not "%RC%"=="0" exit /b 1

echo.
echo GOTOVO. Portable program: build\dist-win-arm64\DnevnikBrzePoste.exe
echo        Program za instalaciju: build\dist-win-arm64-instalacija\DnevnikBrzePoste\
endlocal
