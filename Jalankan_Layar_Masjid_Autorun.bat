@echo off
title Autorun Layar Masjid (Kiosk Mode)
cd /d "%~dp0"

set "APP_DIR=%~dp0"
set "URL=http://localhost:8080/index.html"
set "SERVER_OK=0"

netstat -ano | findstr /R /C:":8080 .*LISTENING" >nul 2>&1
if %errorlevel%==0 (
  set "SERVER_OK=1"
  goto :launch_browser
)

where py >nul 2>&1
if %errorlevel%==0 (
  if exist "%~dp0server_lan.py" (
    start "Server Layar Masjid" /min /d "%~dp0." py "%~dp0server_lan.py"
  ) else (
    start "Server Layar Masjid" /min /d "%~dp0." py -m http.server 8080
  )
  set "SERVER_OK=1"
  timeout /t 2 /nobreak >nul
  goto :launch_browser
)

where python >nul 2>&1
if %errorlevel%==0 (
  if exist "%~dp0server_lan.py" (
    start "Server Layar Masjid" /min /d "%~dp0." python "%~dp0server_lan.py"
  ) else (
    start "Server Layar Masjid" /min /d "%~dp0." python -m http.server 8080
  )
  set "SERVER_OK=1"
  timeout /t 2 /nobreak >nul
  goto :launch_browser
)

echo [INFO] Python tidak ditemukan. Membuka file lokal secara langsung...
set "URL=file:///%APP_DIR:\=/%index.html"

:launch_browser
set "BROWSER="
if exist "%ProgramFiles%\Google\Chrome\Application\chrome.exe" set "BROWSER=%ProgramFiles%\Google\Chrome\Application\chrome.exe"
if not defined BROWSER if exist "%ProgramFiles(x86)%\Google\Chrome\Application\chrome.exe" set "BROWSER=%ProgramFiles(x86)%\Google\Chrome\Application\chrome.exe"
if not defined BROWSER if exist "%LocalAppData%\Google\Chrome\Application\chrome.exe" set "BROWSER=%LocalAppData%\Google\Chrome\Application\chrome.exe"
if not defined BROWSER for /f "delims=" %%i in ('where chrome 2^>nul') do if not defined BROWSER set "BROWSER=%%i"

if not defined BROWSER if exist "%ProgramFiles(x86)%\Microsoft\Edge\Application\msedge.exe" set "BROWSER=%ProgramFiles(x86)%\Microsoft\Edge\Application\msedge.exe"
if not defined BROWSER if exist "%ProgramFiles%\Microsoft\Edge\Application\msedge.exe" set "BROWSER=%ProgramFiles%\Microsoft\Edge\Application\msedge.exe"
if not defined BROWSER for /f "delims=" %%i in ('where msedge 2^>nul') do if not defined BROWSER set "BROWSER=%%i"

if defined BROWSER (
  echo Membuka Layar Masjid mode Kiosk... (Tekan Alt+F4 untuk keluar)
  start "" "%BROWSER%" --kiosk --autoplay-policy=no-user-gesture-required --no-first-run --disable-session-crashed-bubble "%URL%"
) else (
  echo [INFO] Chrome/Edge tidak ditemukan. Membuka browser bawaan...
  start "" "%URL%"
)

exit /b 0
