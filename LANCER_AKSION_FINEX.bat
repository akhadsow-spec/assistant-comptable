@echo off
title AKSION FINEX - Lancement Securise & Diagnostic Poste
color 0B
cd /d "%~dp0"

echo ========================================================
echo    AKSION FINEX - DIAGNOSTIC SANTE PC & DEMARRAGE
echo ========================================================

if not exist "C:\AKSION_FINEX_BACKUPS" mkdir "C:\AKSION_FINEX_BACKUPS"
if exist "aksion_finex_db.json" (
    copy /Y "aksion_finex_db.json" "C:\AKSION_FINEX_BACKUPS\backup_%date:~6,4%-%date:~3,2%-%date:~0,2%_%time:~0,2%h%time:~3,2%.json" >nul
    echo [OK] Sauvegarde de securite effectuee dans C:\AKSION_FINEX_BACKUPS
)

echo [INFO] Verification de l'etat du disque dur...
wmic diskdrive get status | findstr /I "OK" >nul
if %errorlevel%==0 (
    echo [OK] Disque dur / SSD : Etat de sante normal.
) else (
    echo [ALERTE] Anomalie disque detectee ! Sauvegardez vos donnees sur cle USB immediatement.
    pause
)

echo [INFO] Demarrage d'AKSION FINEX en mode local protege (127.0.0.1)...
streamlit run app.py --server.address 127.0.0.1 --server.headless false
pause
