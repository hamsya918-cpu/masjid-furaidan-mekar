@echo off
title Pasang atau Hapus Autorun Windows - Layar Masjid
cd /d "%~dp0"

set "TARGET=%~dp0Jalankan_Layar_Masjid_Autorun.bat"
set "WORKDIR=%~dp0"
set "SHORTCUT=%APPDATA%\Microsoft\Windows\Start Menu\Programs\Startup\Layar_Masjid.lnk"

if not exist "%TARGET%" (
  echo [GAGAL] File Jalankan_Layar_Masjid_Autorun.bat tidak ditemukan di folder ini.
  pause
  exit /b 1
)

:menu
cls
echo ================================================================
echo   Pengaturan Autorun Windows - Layar Jadwal Sholat Masjid
echo ================================================================
echo.
if exist "%SHORTCUT%" (
  echo   Status saat ini : AUTORUN AKTIF
) else (
  echo   Status saat ini : AUTORUN NONAKTIF
)
echo   File target     : %TARGET%
echo   Lokasi shortcut : %SHORTCUT%
echo.
echo   [1] Pasang Autorun (otomatis jalan saat Windows menyala)
echo   [2] Hapus Autorun
echo   [3] Keluar
echo.
set "PILIH="
set /p "PILIH=Pilih nomor (1/2/3): "

if "%PILIH%"=="1" goto :install
if "%PILIH%"=="2" goto :uninstall
if "%PILIH%"=="3" goto :eof
goto :menu

:install
powershell -NoProfile -ExecutionPolicy Bypass -Command "$ws = New-Object -ComObject WScript.Shell; $sc = $ws.CreateShortcut($env:SHORTCUT); $sc.TargetPath = $env:TARGET; $sc.WorkingDirectory = $env:WORKDIR; $sc.WindowStyle = 7; $sc.Description = 'Autorun Layar Jadwal Sholat Masjid'; $sc.Save()"
if exist "%SHORTCUT%" (
  echo.
  echo [BERHASIL] Autorun sudah terpasang!
  echo Layar Masjid akan otomatis terbuka mode Kiosk saat Windows menyala.
  echo Catatan: Untuk menguji tanpa restart, jalankan Jalankan_Layar_Masjid_Autorun.bat.
) else (
  echo.
  echo [GAGAL] Tidak dapat membuat shortcut Startup.
)
echo.
pause
goto :eof

:uninstall
if exist "%SHORTCUT%" (
  del /f /q "%SHORTCUT%"
  echo.
  echo [BERHASIL] Autorun sudah dihapus dari Startup Windows.
) else (
  echo.
  echo [INFO] Shortcut Autorun memang belum terpasang.
)
echo.
pause
goto :eof
