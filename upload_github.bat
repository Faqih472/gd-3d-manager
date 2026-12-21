@echo off
setlocal
cd /d "%~dp0"
title Upload ke GitHub
set USER=Faqih472
set REPO=gd-3d-manager
set DESC=Desktop app untuk kelola aset 3D di Google Drive: pratinjau 3D, integrasi Blender, sinkron realtime.
set URL=https://github.com/%USER%/%REPO%.git

where git >nul 2>&1
if errorlevel 1 (
  echo Git belum terpasang. Pasang dari https://git-scm.com/download/win lalu jalankan file ini lagi.
  pause
  exit /b 1
)

if not exist .git (
  git init -b main
  git add -A
  git commit -m "feat: Mahakarya3D v1.1.0"
)
git branch -M main
git config user.name >nul 2>&1 || git config user.name "%USER%"
git config user.email >nul 2>&1 || git config user.email "%USER%@users.noreply.github.com"

echo.
echo [1/3] Memeriksa repo %USER%/%REPO% di GitHub...
set GIT_TERMINAL_PROMPT=0
git ls-remote %URL% >nul 2>&1
set EXISTS=%errorlevel%
set GIT_TERMINAL_PROMPT=

if not "%EXISTS%"=="0" (
  where gh >nul 2>&1
  if not errorlevel 1 (
    gh auth status >nul 2>&1 || gh auth login
    gh repo create %USER%/%REPO% --public --description "%DESC%"
    gh repo edit %USER%/%REPO% --add-topic google-drive --add-topic blender --add-topic 3d --add-topic asset-manager --add-topic pyside6 --add-topic python >nul 2>&1
  ) else (
    start "" "https://github.com/new?name=%REPO%&description=Desktop+app+untuk+kelola+aset+3D+di+Google+Drive&visibility=public"
    echo.
    echo Di browser: klik Create repository.
    echo JANGAN centang Add a README atau Add license, biarkan kosong.
    echo Setelah repo dibuat, tekan tombol apa saja di sini.
    pause >nul
  )
)

echo.
echo [2/3] Mengirim semua file...
git remote remove origin >nul 2>&1
git remote add origin %URL%
git push -u origin main
if not errorlevel 1 goto selesai

echo.
echo Push ditolak: repo di GitHub sudah berisi README atau LICENSE buatan GitHub.
echo [3/3] Menggabungkan, versi proyek ini yang dipakai bila bentrok...
git pull origin main --allow-unrelated-histories --no-rebase -X ours --no-edit
if errorlevel 1 (
  echo Gagal menggabungkan. Kirim hasil jendela ini ke Claude.
  pause
  exit /b 1
)
git push -u origin main
if errorlevel 1 (
  echo Push gagal. Kirim hasil jendela ini ke Claude.
  pause
  exit /b 1
)

:selesai
echo.
echo SELESAI. Semua file sudah di: https://github.com/%USER%/%REPO%
echo Untuk membuat installer otomatis: git tag v1.1.0   lalu   git push origin v1.1.0
pause
