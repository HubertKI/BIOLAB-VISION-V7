@echo off
chcp 65001 >nul
set PYTHONUTF8=1
title Installateur Autonome BIOLAB_VISION 7.0 (NEBULA v7.8 Pilotage) - CEG de Diabo
color 0B
cd /d "%~dp0"

if not exist "%~dp0server.py" (
    color 4F
    echo [ERREUR] Veuillez d'abord extraire le fichier ZIP avant de lancer l'installateur.
    pause
    exit /b 1
)

set "DEST=%LOCALAPPDATA%\BIOLAB_VISION_CEG_Diabo"
echo ========================================================================
echo   INSTALLATION / MISE A JOUR DE BIOLAB_VISION 7.0 ^(NEBULA v7.8 Pilotage^)
echo   Dossier : %DEST%
echo   Fenetre Windows native : AUCUNE FENETRE NOIRE, AUCUN NAVIGATEUR A OUVRIR !
echo   Pour quitter le logiciel : fermez simplement la fenetre BIOLAB_VISION.
echo ========================================================================
echo.

REM 1. Fermer proprement toute ancienne instance active sur le port 8088
for /f "tokens=5" %%a in ('netstat -aon ^| findstr ":8088 " ^| findstr "LISTENING"') do (
    taskkill /F /PID %%a >nul 2>nul
)
timeout /t 1 /nobreak >nul

if not exist "%DEST%" mkdir "%DEST%"

REM 2. Proteger la base de donnees existante
set "KEEP_DB=0"
set "IS_UPDATE=0"
set "SAUVEGARDE=%DEST%_SAUVEGARDE_AVANT_MAJ"
if exist "%DEST%\data\ceg_diabo.db" (
    set "KEEP_DB=1"
    set "IS_UPDATE=1"
    echo   [PROTECTION] Conservation integrale de vos donnees scolaires existantes...
    copy /Y "%DEST%\data\ceg_diabo.db" "%TEMP%\biolab_keep_ceg_diabo.db" >nul
)

REM 2bis. Mise a jour uniquement : sauvegarder le dossier complet (code + donnees) avant d'ecraser quoi que ce soit
if "%IS_UPDATE%"=="1" (
    echo   [SECURITE] Sauvegarde de la version actuelle avant mise a jour...
    if exist "%SAUVEGARDE%" rmdir /S /Q "%SAUVEGARDE%" >nul 2>nul
    robocopy "%DEST%" "%SAUVEGARDE%" /MIR /NFL /NDL /NJH /NJS >nul
    if errorlevel 8 (
        color 4F
        echo [ERREUR] Impossible de sauvegarder la version actuelle. Mise a jour annulee par securite.
        pause
        exit /b 1
    )
)

REM 3. Copier les fichiers du logiciel et le moteur Python embarque
xcopy "%~dp0*" "%DEST%\" /E /I /Y /Q >nul

if "%KEEP_DB%"=="1" (
    copy /Y "%TEMP%\biolab_keep_ceg_diabo.db" "%DEST%\data\ceg_diabo.db" >nul
    del /Q "%TEMP%\biolab_keep_ceg_diabo.db" >nul 2>nul
)

REM 4. Debloquer les binaires Windows et creer le raccourci direct pythonw.exe sur le Bureau
powershell -NoProfile -ExecutionPolicy Bypass -File "%DEST%\_creer_raccourci.ps1" "%DEST%"

REM 5. Verifier que la nouvelle version demarre correctement avant de la proposer a l'utilisateur
set "PY_EXE=%DEST%\runtime_python_win64\python.exe"
if not exist "%PY_EXE%" set "PY_EXE=python"
set "BIOLAB_DATA_DIR=%DEST%\data"
"%PY_EXE%" "%DEST%\server.py" --verifier-maj
set "VERIF_CODE=%errorlevel%"
set "BIOLAB_DATA_DIR="

if not "%VERIF_CODE%"=="0" (
    if "%IS_UPDATE%"=="1" (
        color 4F
        echo.
        echo   [ECHEC] La nouvelle version n'a pas passe le controle apres mise a jour.
        echo   [RESTAURATION] Retour automatique a la version precedente, qui fonctionnait...
        rmdir /S /Q "%DEST%" >nul 2>nul
        robocopy "%SAUVEGARDE%" "%DEST%" /MIR /NFL /NDL /NJH /NJS >nul
        echo   [OK] Version precedente restauree. Vos donnees n'ont pas ete touchees.
        echo   Ouverture de la version restauree...
        if exist "%DEST%\runtime_python_win64\pythonw.exe" (
            start "" "%DEST%\runtime_python_win64\pythonw.exe" "%DEST%\server.py"
        ) else (
            call "%DEST%\LANCER_BIOLAB_VISION.bat"
        )
        timeout /t 2 >nul
        pause
        exit /b 1
    ) else (
        color 4F
        echo.
        echo   [ERREUR] La premiere installation n'a pas passe le controle de demarrage.
        echo   Contactez le support technique avant d'utiliser le logiciel.
        pause
        exit /b 1
    )
)

REM 6. Mise a jour reussie : la sauvegarde de securite n'est plus necessaire
if "%IS_UPDATE%"=="1" if exist "%SAUVEGARDE%" rmdir /S /Q "%SAUVEGARDE%" >nul 2>nul

echo.
echo   [SUCCES] Installation terminee ! Ouverture de la fenetre BIOLAB_VISION...
if exist "%DEST%\runtime_python_win64\pythonw.exe" (
    start "" "%DEST%\runtime_python_win64\pythonw.exe" "%DEST%\server.py"
) else (
    call "%DEST%\LANCER_BIOLAB_VISION.bat"
)
timeout /t 2 >nul
exit /b 0
