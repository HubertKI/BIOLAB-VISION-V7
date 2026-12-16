@echo off
chcp 65001 >nul
title Arret du serveur local BIOLAB_VISION (Port 8088)
color 0E
echo Recherche du moteur local BIOLAB_VISION en arriere-plan ^(Port 8088^)...
for /f "tokens=5" %%a in ('netstat -aon ^| findstr ":8088 " ^| findstr "LISTENING"') do (
    taskkill /F /PID %%a >nul 2>nul
)
echo [OK] Le serveur local en arriere-plan a ete arrete proprement.
timeout /t 2 >nul
exit /b 0
