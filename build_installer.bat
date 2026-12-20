@echo off
setlocal
cd /d "%~dp0"
title Build Mahakarya3D Setup
echo [1/4] Menyiapkan Python...
set PY=
for %%V in (3.12 3.11 3.13) do (
  if not defined PY (
    py -%%V -c "import sys" >nul 2>&1 && set PY=py -%%V
  )
)
if not defined PY (
  echo Python 3.12 belum terpasang. Pasang dari python.org dan centang "Add Python to PATH".
  pause & exit /b 1
)
if not exist .venv\Scripts\python.exe %PY% -m venv .venv
echo [2/4] Memasang paket...
.venv\Scripts\python.exe -m pip install --upgrade pip
.venv\Scripts\python.exe -m pip install --only-binary=:all: -r requirements.txt pyinstaller
if errorlevel 1 ( echo GAGAL memasang paket. & pause & exit /b 1 )
echo [3/4] Membuat aplikasi (PyInstaller)...
.venv\Scripts\python.exe -m PyInstaller --noconfirm mahakarya3d.spec
if errorlevel 1 ( echo GAGAL build aplikasi. & pause & exit /b 1 )
echo [4/4] Membuat installer (Inno Setup)...
set ISCC=
if exist "%ProgramFiles(x86)%\Inno Setup 6\ISCC.exe" set ISCC=%ProgramFiles(x86)%\Inno Setup 6\ISCC.exe
if exist "%LOCALAPPDATA%\Programs\Inno Setup 6\ISCC.exe" set ISCC=%LOCALAPPDATA%\Programs\Inno Setup 6\ISCC.exe
if not defined ISCC (
  echo Inno Setup 6 belum terpasang. Unduh di https://jrsoftware.org/isdl.php lalu jalankan file ini lagi.
  echo Aplikasi tanpa installer ada di: dist\Mahakarya3D\Mahakarya3D.exe
  pause & exit /b 1
)
"%ISCC%" installer\mahakarya3d.iss
if errorlevel 1 ( echo GAGAL membuat installer. & pause & exit /b 1 )
echo.
echo SELESAI. Installer: dist-installer\Mahakarya3D-Setup.exe
explorer dist-installer
pause
