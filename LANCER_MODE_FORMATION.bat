@echo off
chcp 65001 >nul
set PYTHONUTF8=1
title BIOLAB_VISION - MODE FORMATION (base d'entrainement separee)
color 0E
cd /d "%~dp0"

if not exist "%~dp0server.py" (
    color 4F
    echo ========================================================================
    echo   [IMPORTANT] VOUS AVEZ DOUBLE-CLIQUE DANS LE .ZIP SANS L'EXTRAIRE !
    echo   Faites d'abord un clic droit sur le fichier .zip -^> "Extraire tout..."
    echo   puis lancez ce fichier depuis le nouveau dossier extrait !
    echo ========================================================================
    pause
    exit /b 1
)

echo ========================================================================
echo   BIOLAB_VISION - MODE FORMATION
echo   Base de donnees d'entrainement totalement separee (dossier
echo   "data_formation"). Vos vraies donnees d'etablissement ("data")
echo   ne sont ni lues ni modifiees par cette fenetre.
echo   Un bandeau orange rappelle en permanence que vous etes en formation.
echo ========================================================================
echo.

set "BIOLAB_DATA_DIR=%~dp0data_formation"

for /f "tokens=5" %%a in ('netstat -aon ^| findstr ":8098 " ^| findstr "LISTENING"') do (
    taskkill /F /PID %%a >nul 2>nul
)

if exist "%~dp0runtime_python_win64\python.exe" (
    "%~dp0runtime_python_win64\python.exe" -u server.py --port 8098 --demo --formation
) else (
    where python >nul 2>nul
    if errorlevel 1 (
        color 4F
        echo [ERREUR] Python introuvable sur ce PC. Utilisez le pack AUTONOME Windows 64 bits.
        pause
        exit /b 1
    )
    python -u server.py --port 8098 --demo --formation
)
pause
