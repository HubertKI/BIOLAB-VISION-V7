@echo off
chcp 65001 >nul
set PYTHONUTF8=1
cd /d "%~dp0"
where python >nul 2>nul
if errorlevel 1 (
    echo [ERREUR] Python 3 est necessaire pour preparer une archive.
    echo Installez Python 3.12 64 bits sur le poste de preparation, puis relancez ce fichier.
    pause
    exit /b 1
)
python "%~dp0tools\preparer_pack_windows.py" --source "%~dp0" %*
if errorlevel 1 (
    echo [ERREUR] La preparation du pack a echoue.
    pause
    exit /b 1
)
echo.
echo Pack prepare. Verifiez le rapport JSON situe a cote du ZIP.
pause
