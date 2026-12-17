@echo off
chcp 65001 >nul
set PYTHONUTF8=1
title BIOLAB_VISION - Verification de l'installation (tests automatises)
color 0B
cd /d "%~dp0"

if not exist "%~dp0tests" (
    color 4F
    echo ========================================================================
    echo   [ERREUR] Le dossier "tests" est introuvable a cet emplacement.
    echo   Verifiez que vous avez bien extrait l'integralite du pack BIOLAB_VISION.
    echo ========================================================================
    pause
    exit /b 1
)

echo ========================================================================
echo   BIOLAB_VISION - Verification de l'installation
echo   Ces tests travaillent uniquement dans des dossiers temporaires :
echo   votre base de donnees reelle (data\ceg_diabo.db) n'est jamais touchee.
echo ========================================================================
echo.

if exist "%~dp0runtime_python_win64\python.exe" (
    "%~dp0runtime_python_win64\python.exe" -m unittest discover -s tests -p "test*.py" -v
) else (
    where python >nul 2>nul
    if errorlevel 1 (
        color 4F
        echo [ERREUR] Python introuvable sur ce PC. Utilisez le pack AUTONOME Windows 64 bits.
        pause
        exit /b 1
    )
    python -m unittest discover -s tests -p "test*.py" -v
)

echo.
if errorlevel 1 (
    color 4F
    echo ========================================================================
    echo   [ATTENTION] Certains tests ont echoue. Notez le message ci-dessus
    echo   et contactez le support technique avant de l'utiliser en production.
    echo ========================================================================
) else (
    color 0A
    echo ========================================================================
    echo   [OK] Tous les tests automatises ont reussi. L'installation est saine.
    echo ========================================================================
)
pause
