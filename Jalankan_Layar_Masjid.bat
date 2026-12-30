@echo off
title Server Layar Masjid Offline & Online (http://localhost:8080)
cd /d "%~dp0"

echo ========================================================
echo   DAM Masjid - Mode Offline & Online
echo   Semua font, foto, dan background tersimpan lokal di
echo   folder assets\ sehingga tetap jalan tanpa internet.
echo   Alamat: http://localhost:8080/index.html
echo   (Atau klik dua kali index.html langsung tanpa server)
echo ========================================================
echo.

set "CHROME="
if exist "%ProgramFiles%\Google\Chrome\Application\chrome.exe" set "CHROME=%ProgramFiles%\Google\Chrome\Application\chrome.exe"
if not defined CHROME if exist "%ProgramFiles(x86)%\Google\Chrome\Application\chrome.exe" set "CHROME=%ProgramFiles(x86)%\Google\Chrome\Application\chrome.exe"
if not defined CHROME if exist "%LocalAppData%\Google\Chrome\Application\chrome.exe" set "CHROME=%LocalAppData%\Google\Chrome\Application\chrome.exe"
if not defined CHROME for /f "delims=" %%i in ('where chrome 2^>nul') do if not defined CHROME set "CHROME=%%i"

if defined CHROME (
  start "" cmd /c "timeout /t 1 /nobreak >nul & start "" "%CHROME%" --autoplay-policy=no-user-gesture-required http://localhost:8080/index.html"
) else (
  start "" cmd /c "timeout /t 1 /nobreak >nul & start "" http://localhost:8080/index.html"
)

where py >nul 2>&1
if %errorlevel%==0 (
  if exist "%~dp0server_lan.py" (
    py "%~dp0server_lan.py"
  ) else (
    py -m http.server 8080
  )
  goto :end
)

where python >nul 2>&1
if %errorlevel%==0 (
  if exist "%~dp0server_lan.py" (
    python "%~dp0server_lan.py"
  ) else (
    python -m http.server 8080
  )
  goto :end
)

echo [INFO] Python tidak ditemukan. Membuka index.html secara langsung (mode offline)...
start "" "%~dp0index.html"

:end
