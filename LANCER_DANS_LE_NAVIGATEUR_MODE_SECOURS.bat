@echo off
chcp 65001 >nul
set PYTHONUTF8=1
title BIOLAB_VISION 7.0 (NEBULA v7.7) - Ouverture dans le navigateur (mode de secours)
color 0B
cd /d "%~dp0"

REM Mode de secours : ouvre BIOLAB_VISION dans le navigateur au lieu de la fenetre Windows native.
REM Utile si la fenetre native ne s'affiche pas correctement sur un ancien PC.
REM Le moteur reste actif en arriere-plan : pour l'arreter, utilisez ARRETER_SERVEUR_ARRIERE_PLAN.bat

if not exist "%~dp0server.py" (
    color 4F
    echo [ERREUR] Veuillez d'abord extraire le fichier ZIP ^(clic droit -^> Extraire tout...^).
    pause
    exit /b 1
)

if exist "%~dp0runtime_python_win64\pythonw.exe" (
    start "" "%~dp0runtime_python_win64\pythonw.exe" "%~dp0server.py" --navigateur
    exit /b 0
)
where pythonw >nul 2>nul
if %errorlevel%==0 (
    start "" pythonw "%~dp0server.py" --navigateur
    exit /b 0
)
where python >nul 2>nul
if %errorlevel%==0 (
    start "" /min python -u "%~dp0server.py" --navigateur
    exit /b 0
)
color 4F
echo Python n'a pas ete detecte sur ce PC. Utilisez le pack AUTONOME Windows64.
pause
exit /b 1
