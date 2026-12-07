@echo off
REM ============================================================================
REM  Dnevnik brze poste - Windows build (64-bit)
REM  Pokretanje iz korena projekta:  packaging\build_windows_x64.bat
REM  Preduslovi:
REM    - Python 3.15 za Windows, 64-bitna verzija (python.org, "Windows installer (64-bit)")
REM      sa "py launcher"-om (podrazumevano se instalira).
REM  Rezultat:
REM    build\dist-win-x64\DnevnikBrzePoste.exe   (jedan portable fajl, bez instalacije)
REM    build\dist-win-x64-instalacija\DnevnikBrzePoste\   (program u folderu, za packaging\build_installer.bat)
REM ============================================================================
setlocal
cd /d "%~dp0\.."

REM Python se bira preko "py" launcher-a; ako on ne postoji, pre pokretanja zadati putanju:
REM   set BASE_PYTHON=C:\Putanja\do\Python315-64\python.exe
if not defined BASE_PYTHON set BASE_PYTHON=py -3.15-64

%BASE_PYTHON% -c "import struct,sys; assert sys.version_info[:2]==(3,15) and struct.calcsize('P')*8==64; print('Python', sys.version)"
if errorlevel 1 (
  echo GRESKA: Nije pronadjen 64-bitni Python 3.15 ^(%BASE_PYTHON%^).
  echo Instalirajte "Windows installer ^(64-bit^)" sa python.org ili postavite BASE_PYTHON.
  exit /b 1
)

if not exist build\venv-win-x64 (
  %BASE_PYTHON% -m venv build\venv-win-x64 || exit /b 1
)
set PY=build\venv-win-x64\Scripts\python.exe
%PY% -m pip install --upgrade pip || exit /b 1
%PY% -m pip install -r requirements-dev.txt || exit /b 1

echo.
echo === Automatski testovi ===
%PY% -m pytest -q -p no:cacheprovider
if errorlevel 1 (
  echo GRESKA: Testovi nisu prosli. Build se prekida.
  exit /b 1
)

echo.
echo === PyInstaller build ===
%PY% -m PyInstaller --noconfirm --clean --distpath build\dist-win-x64 --workpath build\work-win-x64 packaging\DnevnikBrzePoste.spec
if errorlevel 1 exit /b 1

echo.
echo === PyInstaller build: program u folderu (za instalaciju) ===
set DNEVNIK_PAKOVANJE=folder
%PY% -m PyInstaller --noconfirm --clean --distpath build\dist-win-x64-instalacija --workpath build\work-win-x64-instalacija packaging\DnevnikBrzePoste.spec
set RC=%ERRORLEVEL%
set DNEVNIK_PAKOVANJE=
if not "%RC%"=="0" exit /b 1

echo.
echo GOTOVO. Portable program: build\dist-win-x64\DnevnikBrzePoste.exe
echo        Program za instalaciju: build\dist-win-x64-instalacija\DnevnikBrzePoste\
endlocal
