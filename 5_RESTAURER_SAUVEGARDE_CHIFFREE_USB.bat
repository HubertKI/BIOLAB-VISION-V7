@echo off
chcp 65001 >nul
set PYTHONUTF8=1
title BIOLAB_VISION 7.4 - Restauration d'une sauvegarde chiffree (cle USB)
color 0B
cd /d "%~dp0"
echo ========================================================================
echo   RESTAURATION D'UNE SAUVEGARDE CHIFFREE (.biolab_enc)
echo   La base active n'est PAS ecrasee : le fichier dechiffre et verifie
echo   est depose dans data\backups\ puis restaure par le Directeur dans
echo   Parametres ^> Sauvegardes ^> Restaurer ^(archive automatique avant^).
echo ========================================================================
echo.
set "SRC_FILE=%~1"
if "%SRC_FILE%"=="" set /p SRC_FILE="Glissez ici le fichier .biolab_enc puis Entree : "
set "SRC_FILE=%SRC_FILE:"=%"
if not exist "%SRC_FILE%" (
    echo Fichier introuvable : %SRC_FILE%
    pause
    exit /b 1
)
set "PY_EXE="
if exist "%~dp0runtime_python_win64\python.exe" set "PY_EXE="%~dp0runtime_python_win64\python.exe""
if not defined PY_EXE (
    where python >nul 2>nul && set "PY_EXE=python"
)
if not defined PY_EXE (
    where py >nul 2>nul && set "PY_EXE=py -3"
)
if not defined PY_EXE (
    echo Python introuvable. Utilisez le pack AUTONOME.
    pause
    exit /b 1
)
%PY_EXE% "%~dp0server.py" --restaurer-usb "%SRC_FILE%"
echo.
pause
