@echo off
chcp 65001 >nul
set PYTHONUTF8=1
title BIOLAB_VISION 7.0 (NEBULA v7.8) - Ouverture de la fenetre Windows
color 0B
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

if exist "%~dp0runtime_python_win64\pythonw.exe" (
    start "" "%~dp0runtime_python_win64\pythonw.exe" "%~dp0server.py"
    exit /b 0
)

where pythonw >nul 2>nul
if %errorlevel%==0 (
    start "" pythonw "%~dp0server.py"
    exit /b 0
)

where python >nul 2>nul
if %errorlevel%==0 (
    start "" /min python -u "%~dp0server.py"
    exit /b 0
)

where py >nul 2>nul
if %errorlevel%==0 (
    start "" /min py -3 -u "%~dp0server.py"
    exit /b 0
)

color 4F
echo Python n'a pas ete detecte sur ce PC. Utilisez le pack AUTONOME Windows64.
pause
exit /b 1
