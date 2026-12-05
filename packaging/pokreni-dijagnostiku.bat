@echo off
REM ============================================================================
REM  Dnevnik brze poste - tehnicka provera (dijagnostika)
REM  Stavite ovaj fajl u ISTI folder kao DnevnikBrzePoste-*.exe i pokrenite ga dvoklikom.
REM  Provera radi nad posebnom test bazom; vasa baza podataka se ne dira.
REM  Rezultat: folder "DnevnikBrzePoste-dijagnostika" na radnoj povrsini.
REM ============================================================================
setlocal
cd /d "%~dp0"
set "EXE="
for %%f in (DnevnikBrzePoste*.exe) do set "EXE=%%f"
if not defined EXE (
  echo GRESKA: U ovom folderu nema fajla DnevnikBrzePoste*.exe
  pause
  exit /b 1
)
set "OUT=%USERPROFILE%\Desktop\DnevnikBrzePoste-dijagnostika"
echo Pokrecem: %EXE% --dijagnostika "%OUT%"
echo Provera traje do nekoliko minuta. Na kraju se otvara izvestaj.
start "" /wait "%EXE%" --dijagnostika "%OUT%"
echo Izlazni kod: %ERRORLEVEL%  (0 = sve provere prosle)
if exist "%OUT%\dijagnostika.txt" (
  start "" notepad "%OUT%\dijagnostika.txt"
) else (
  echo GRESKA: izvestaj nije napravljen.
)
pause
endlocal
