@echo off
chcp 65001 >nul
rem Saha - Futbol Analitigi: yerel web uygulamasini baslatir ve tarayicida acar.
cd /d "%~dp0apps\web\saha-analitik"
where node >nul 2>nul || (echo Node.js bulunamadi. https://nodejs.org adresinden Node.js 20+ kurun. & pause & exit /b 1)
start "" /b cmd /c "timeout /t 2 /nobreak >nul && start http://127.0.0.1:4173/"
echo Saha baslatiliyor: http://127.0.0.1:4173/   (Kapatmak icin bu pencerede Ctrl+C)
node preview.mjs
pause
