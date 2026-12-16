@echo off
chcp 65001 >nul
title BIOLAB_VISION - Installation Rapide (CEG de Diabo)
color 1F
cd /d "%~dp0"

if not exist "%~dp0server.py" (
    color 4F
    echo ========================================================================
    echo   [IMPORTANT] VOUS AVEZ OUVERT CE FICHIER DIRECTEMENT DANS LE .ZIP !
    echo   Faites d'abord un clic droit sur le fichier .zip telecharge,
    echo   cliquez sur "Extraire tout...", puis ouvrez le dossier extrait !
    echo ========================================================================
    pause
    exit /b 1
)

echo ========================================================================
echo   BIOLAB_VISION (v5.2) — COLLEGE D'ENSEIGNEMENT GENERAL DE DIABO
echo   Preparation du Poste Local Windows (100%% Hors-Ligne)
echo ========================================================================
echo.

where python >nul 2>nul
if %ERRORLEVEL% NEQ 0 (
    color 4F
    echo [ATTENTION] Python 3 n'est pas encore installe sur cet ordinateur.
    echo 1. Installez Python 3 pour Windows ^(python-3.12-amd64.exe^)
    echo 2. Cochez la case "Add Python to PATH" en bas de l'ecran
    pause
    exit /b 1
)

echo Nettoyage de l'ancien raccourci v4 eventuel et creation du raccourci BIOLAB_VISION...
powershell -NoProfile -ExecutionPolicy Bypass -Command ^
  "$desk=[Environment]::GetFolderPath('Desktop'); Remove-Item -Path ($desk + '\Logiciel CEG de Diabo.lnk') -Force -ErrorAction SilentlyContinue; $s=(New-Object -COM WScript.Shell).CreateShortcut($desk + '\BIOLAB_VISION - CEG de Diabo.lnk'); $s.TargetPath='%~dp02_LANCER_LOGICIEL_CEG_DIABO.bat'; $s.WorkingDirectory='%~dp0'; $s.IconLocation='shell32.dll,13'; $s.Description='BIOLAB_VISION v5.2 - CEG de Diabo'; $s.Save()"

echo.
echo ========================================================================
echo   INSTALLATION TERMINEE !
echo   L'ancien raccourci a ete remplace par "BIOLAB_VISION - CEG de Diabo".
echo   Lancement immediat de la nouvelle version BIOLAB_VISION...
echo ========================================================================
echo.
call "%~dp02_LANCER_LOGICIEL_CEG_DIABO.bat"
