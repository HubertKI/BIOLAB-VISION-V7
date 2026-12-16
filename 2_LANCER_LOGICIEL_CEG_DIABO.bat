@echo off
chcp 65001 >nul
title BIOLAB_VISION 7.0 NEBULA (v7.8 Pilotage) - Serveur Local CEG de Diabo (Port 8088)
color 0B
cd /d "%~dp0"

if not exist "%~dp0server.py" (
    color 4F
    echo ========================================================================
    echo   [IMPORTANT] VOUS AVEZ DOUBLE-CLIQUE DANS LE .ZIP SANS L'EXTRAIRE !
    echo   Faites d'abord un clic droit sur le fichier .zip -> "Extraire tout..."
    echo   puis lancez ce fichier depuis le nouveau dossier extrait !
    echo ========================================================================
    pause
    exit /b 1
)

echo ========================================================================
echo   BIOLAB_VISION 7.0 NEBULA (v7.8 Pilotage) — COLLEGE D'ENSEIGNEMENT GENERAL DE DIABO
echo   Fermeture automatique des anciennes instances (ports 8080 / 8088)...
echo ========================================================================

for /f "tokens=5" %%a in ('netstat -aon ^| findstr ":8080 " ^| findstr "LISTENING"') do (
    taskkill /F /PID %%a >nul 2>nul
)
for /f "tokens=5" %%a in ('netstat -aon ^| findstr ":8088 " ^| findstr "LISTENING"') do (
    taskkill /F /PID %%a >nul 2>nul
)

echo.
echo   DEMARRAGE DE BIOLAB_VISION SUR LE NOUVEAU PORT DEDIE http://127.0.0.1:8088
echo   ^(La fenetre BIOLAB_VISION va s'ouvrir des que le serveur est pret ; la fermer arrete le logiciel^)
echo.
echo   PREMIER LANCEMENT : l'assistant vous demande de creer le compte Directeur
echo   ^(mot de passe de 8 caracteres minimum - aucun code par defaut^).
echo   Les autres comptes sont crees ensuite par le Directeur.
echo.

if exist "%~dp0runtime_python_win64\python.exe" (
    "%~dp0runtime_python_win64\python.exe" -u server.py
) else (
    python -u server.py
)
pause
