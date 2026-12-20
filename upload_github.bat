@echo off
setlocal
cd /d "%~dp0"
title Upload Mahakarya3D ke GitHub
set USER=Faqih472
set REPO=mahakarya3d
set DESC=Gudang aset 3D di Google Drive: pratinjau 3D, integrasi Blender, dan sinkron realtime.

where git >nul 2>&1
if errorlevel 1 (
  echo Git belum terpasang. Pasang dulu dari https://git-scm.com/download/win lalu jalankan file ini lagi.
  pause & exit /b 1
)
git branch -M main

where gh >nul 2>&1
if not errorlevel 1 (
  gh auth status >nul 2>&1 || gh auth login
  git remote remove origin >nul 2>&1
  gh repo create %USER%/%REPO% --public --description "%DESC%" --source . --remote origin --push
  goto selesai
)

echo GitHub CLI tidak ditemukan, memakai cara browser.
start "" "https://github.com/new?name=%REPO%&description=Gudang+aset+3D+Google+Drive+%%7C+pratinjau+3D+%%7C+integrasi+Blender&visibility=public"
echo.
echo Di browser: klik "Create repository" (JANGAN centang Add a README).
echo Setelah repo dibuat, tekan tombol apa saja di sini.
pause >nul
git remote remove origin >nul 2>&1
git remote add origin https://github.com/%USER%/%REPO%.git
git push -u origin main

:selesai
echo.
echo Selesai. Cek: https://github.com/%USER%/%REPO%
echo Untuk membuat installer otomatis di GitHub:  git tag v1.1.0  lalu  git push origin v1.1.0
pause
