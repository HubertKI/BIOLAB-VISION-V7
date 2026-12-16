@echo off
chcp 65001 >nul
title BIOLAB_VISION 7.4 — Activation du Mode Réseau Local Wi-Fi (Poste Directeur / Censeur)
color 1F
echo ============================================================================
echo   BIOLAB_VISION 7.4 (NEBULA Hardened) — CEG DE DIABO
echo   OUVERTURE CONTROLEE DU PORT 8088 AU SEUL RESEAU LOCAL PRIVE DU COLLEGE
echo ============================================================================
echo.
echo SECURITE : la regle creee est limitee
echo   - au profil reseau PRIVE uniquement (jamais "Public" : cafe, hotspot inconnu...)
echo   - aux ordinateurs du MEME sous-reseau local (remoteip=LocalSubnet)
echo Pensez aussi a activer "Autoriser le reseau local" dans BIOLAB :
echo   Systeme ^> Parametres ^> Securite, puis redemarrez le logiciel.
echo.
net session >nul 2>&1
if %errorlevel% neq 0 (
    color 4F
    echo [ADMIN REQUIS] Faites un clic droit sur ce fichier puis
    echo                "Executer en tant qu'administrateur".
    pause
    exit /b 1
)
netsh advfirewall firewall delete rule name="BIOLAB_VISION_CEG_DIABO_8088" >nul 2>&1
netsh advfirewall firewall add rule name="BIOLAB_VISION_CEG_DIABO_8088" dir=in action=allow protocol=TCP localport=8088 profile=private remoteip=LocalSubnet
if %errorlevel% equ 0 (
    echo [OK] Pare-feu configure : port 8088, profil Prive, sous-reseau local uniquement.
) else (
    echo [ERREUR] La regle de pare-feu n'a pas pu etre creee.
)
echo.
echo IMPORTANT : verifiez que le Wi-Fi du college est classe en "Reseau prive"
echo (Parametres Windows ^> Reseau et Internet ^> Proprietes du Wi-Fi).
echo.
echo Adresse(s) IP locale(s) de cet ordinateur a communiquer aux collegues :
echo ----------------------------------------------------------------------------
ipconfig | findstr /i "IPv4"
echo ----------------------------------------------------------------------------
echo (Exemple a saisir chez les collegues : 192.168.1.15:8088)
echo.
echo Pour FERMER l'acces reseau : netsh advfirewall firewall delete rule name="BIOLAB_VISION_CEG_DIABO_8088"
echo.
pause
