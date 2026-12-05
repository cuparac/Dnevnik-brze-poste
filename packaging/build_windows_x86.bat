@echo off
REM ============================================================================
REM  Dnevnik brze poste - Windows build (32-bit)
REM  Pokretanje iz korena projekta:  packaging\build_windows_x86.bat
REM  Preduslovi:
REM    - Python 3.15 za Windows, 32-bitna verzija (python.org, "Windows installer (32-bit)")
REM      sa "py launcher"-om (podrazumevano se instalira).
REM    - Inno Setup 6 (jrsoftware.org) - samo za instalacioni paket; bez njega se pravi samo folder.
REM  Rezultat:
REM    build\dist-win-x86\DnevnikBrzePoste\DnevnikBrzePoste.exe   (samostalni program)
REM    build\installer\DnevnikBrzePoste-<verzija>-x86-setup.exe    (instaler)
REM ============================================================================
setlocal
cd /d "%~dp0\.."

REM Python se bira preko "py" launcher-a; ako on ne postoji, pre pokretanja zadati putanju:
REM   set BASE_PYTHON=C:\Putanja\do\Python315-32\python.exe
if not defined BASE_PYTHON set BASE_PYTHON=py -3.15-32

%BASE_PYTHON% -c "import struct,sys; assert sys.version_info[:2]==(3,15) and struct.calcsize('P')*8==32; print('Python', sys.version)"
if errorlevel 1 (
  echo GRESKA: Nije pronadjen 32-bitni Python 3.15 ^(%BASE_PYTHON%^).
  echo Instalirajte "Windows installer ^(32-bit^)" sa python.org ili postavite BASE_PYTHON.
  exit /b 1
)

if not exist build\venv-win-x86 (
  %BASE_PYTHON% -m venv build\venv-win-x86 || exit /b 1
)
set PY=build\venv-win-x86\Scripts\python.exe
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
%PY% -m PyInstaller --noconfirm --clean --distpath build\dist-win-x86 --workpath build\work-win-x86 packaging\DnevnikBrzePoste.spec
if errorlevel 1 exit /b 1

for /f "usebackq delims=" %%v in (`%PY% -c "import sys; sys.path.insert(0, r'src'); import dnevnik; print(dnevnik.__version__)"`) do set APPVER=%%v

set ISCC="%ProgramFiles(x86)%\Inno Setup 6\ISCC.exe"
if not exist %ISCC% set ISCC="%ProgramFiles%\Inno Setup 6\ISCC.exe"
if exist %ISCC% (
  echo.
  echo === Instalacioni paket ===
  %ISCC% /DArch=x86 /DAppVersion=%APPVER% packaging\installer.iss || exit /b 1
) else (
  echo UPOZORENJE: Inno Setup 6 nije pronadjen - instaler nije napravljen, samo folder programa.
)

echo.
echo GOTOVO. Program: build\dist-win-x86\DnevnikBrzePoste\DnevnikBrzePoste.exe
endlocal
