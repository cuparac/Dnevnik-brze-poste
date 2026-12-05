@echo off
REM ============================================================================
REM  Dnevnik brze poste - Windows build (64-bit)
REM  Pokretanje iz korena projekta:  packaging\build_windows_x64.bat
REM  Preduslovi:
REM    - Python 3.15 za Windows, 64-bitna verzija (python.org, "Windows installer (64-bit)")
REM      sa "py launcher"-om (podrazumevano se instalira).
REM    - Inno Setup 6 (jrsoftware.org) - samo za instalacioni paket; bez njega se pravi samo folder.
REM  Rezultat:
REM    build\dist-win-x64\DnevnikBrzePoste\DnevnikBrzePoste.exe   (samostalni program)
REM    build\installer\DnevnikBrzePoste-<verzija>-x64-setup.exe    (instaler)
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

for /f "usebackq delims=" %%v in (`%PY% -c "import sys; sys.path.insert(0, r'src'); import dnevnik; print(dnevnik.__version__)"`) do set APPVER=%%v

set ISCC="%ProgramFiles(x86)%\Inno Setup 6\ISCC.exe"
if not exist %ISCC% set ISCC="%ProgramFiles%\Inno Setup 6\ISCC.exe"
if exist %ISCC% (
  echo.
  echo === Instalacioni paket ===
  %ISCC% /DArch=x64 /DAppVersion=%APPVER% packaging\installer.iss || exit /b 1
) else (
  echo UPOZORENJE: Inno Setup 6 nije pronadjen - instaler nije napravljen, samo folder programa.
)

echo.
echo GOTOVO. Program: build\dist-win-x64\DnevnikBrzePoste\DnevnikBrzePoste.exe
endlocal
