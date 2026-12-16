@echo off
chcp 65001 >nul
set PYTHONUTF8=1
title BIOLAB_VISION 7.4 - Sauvegarde CHIFFREE sur Cle USB (CEG de Diabo)
color 2F
cd /d "%~dp0"

echo ========================================================================
echo   BIOLAB_VISION 7.4 — SAUVEGARDE CHIFFREE ET AUTHENTIFIEE SUR CLE USB
echo ========================================================================
echo.
echo  La sauvegarde est chiffree (PBKDF2-SHA256 + HMAC-SHA256) : une cle USB
echo  perdue ou volee ne revele ni notes, ni finances, ni donnees d'eleves.
echo  NOTEZ LA PHRASE SECRETE EN LIEU SUR : sans elle, aucune restauration.
echo.
set /p USB_DRIVE="Entrez la lettre de votre Cle USB (ex: E ou F) puis Entree : "
set TARGET_DIR=%USB_DRIVE%:\Sauvegardes_BIOLAB_CEG_Diabo

if not exist "%USB_DRIVE%:\" (
    color 4F
    echo [ERREUR] Le lecteur %USB_DRIVE%:\ est introuvable. Branchez la cle USB et reessayez.
    pause
    exit /b 1
)
if not exist "%TARGET_DIR%" mkdir "%TARGET_DIR%"

set "PY_EXE="
if exist "%~dp0runtime_python_win64\python.exe" set "PY_EXE=%~dp0runtime_python_win64\python.exe"
if not defined PY_EXE (
    where python >nul 2>nul && set "PY_EXE=python"
)
if not defined PY_EXE (
    where py >nul 2>nul && set "PY_EXE=py -3"
)
if not defined PY_EXE (
    color 4F
    echo [ERREUR] Python introuvable. Utilisez le pack AUTONOME Windows 64 bits.
    pause
    exit /b 1
)

%PY_EXE% "%~dp0server.py" --sauvegarde-usb "%TARGET_DIR%"
if %errorlevel% neq 0 (
    color 4F
    echo [ERREUR] La sauvegarde chiffree a echoue.
    pause
    exit /b 1
)
echo.
echo ========================================================================
echo   SAUVEGARDE CHIFFREE TERMINEE SUR %TARGET_DIR%
echo   Vous pouvez retirer votre cle USB en toute securite.
echo ========================================================================
echo.
pause
