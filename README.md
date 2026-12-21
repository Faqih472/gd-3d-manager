# 🧊 Mahakarya3D — Google Drive 3D Asset Manager

Gudang aset 3D yang tersimpan di **Google Drive** kamu: lihat, upload, download, dan **pratinjau 3D langsung di aplikasi**, lengkap dengan **integrasi Blender** dan **sinkron realtime** ke Drive selama aplikasi berjalan.

> Aplikasi desktop Windows · Python · PySide6 + OpenGL

## Fitur

- **Google Drive penuh**: login Google, jelajah folder, upload file/folder (drag & drop), download, ganti nama, hapus ke Sampah, pencarian.
- **Pratinjau 3D**: `.glb .gltf .obj .stl .ply` langsung; `.blend .fbx .dae` lewat Blender. Kontrol ala Blender + terbang WASD.
- **Load Texture manual**: kalau tekstur tidak termuat, klik **🖼 Load Texture** dan pilih gambarnya.
- **Mulai Blender**: tombol **🟠 Mulai Blender** membuka Blender langsung. Menu panah: *Project baru*, *Buka project dari workspace*, *Edit file .blend yang dipilih*.
- **Sinkron realtime**: folder kerja `Documents\Mahakarya3D` ⇄ folder `Mahakarya3D` di Drive. Simpan di Blender (Ctrl+S) atau tunggu auto-save 30 detik, file otomatis terkirim ke Drive. Daftar Drive di aplikasi juga ikut diperbarui otomatis.
- **Sembunyikan folder**: klik kanan folder (di pohon kiri atau daftar) → *Sembunyikan folder*. Centang **Tampilkan folder tersembunyi** untuk melihatnya lagi.
- **Installer**: `Mahakarya3D-Setup.exe`, tanpa perlu menjalankan `run.bat`.

## Pasang (pengguna)

1. Buka halaman **[Releases](../../releases)** dan unduh `Mahakarya3D-Setup.exe`.
2. Jalankan installer, lalu buka **Mahakarya3D** dari Start Menu.
3. Pasang [Blender](https://www.blender.org/download/) bila ingin pratinjau `.blend` dan tombol Mulai Blender. Lokasi `blender.exe` dideteksi otomatis; kalau tidak ketemu, aplikasi akan memintamu memilihnya sekali saja.
4. Login Google (lihat bagian berikut).

## Setup Google Drive (sekali saja)

Aplikasi memakai akun Google milikmu sendiri, jadi kamu perlu membuat kredensial OAuth gratis:

1. Buka <https://console.cloud.google.com/> dan buat **project** baru.
2. **APIs & Services → Library** → cari **Google Drive API** → **Enable**.
3. **APIs & Services → OAuth consent screen** → pilih *External* → isi nama aplikasi dan email → pada **Test users** tambahkan email Google yang akan dipakai.
4. **APIs & Services → Credentials → Create credentials → OAuth client ID** → tipe **Desktop app** → **Download JSON**.
5. Di aplikasi, klik **1. Pilih file credentials.json**, pilih file tadi, lalu **2. Masuk dengan Google**. Browser terbuka, izinkan akses.

Tips:
- Taruh file JSON itu bernama `credentials.json` di samping `Mahakarya3D.exe` dan aplikasi akan memasangnya otomatis.
- Jika login diminta ulang tiap 7 hari, ubah status consent screen dari *Testing* ke *In production*.
- **Jangan pernah** meng-commit `credentials.json` / `client_secret*.json` / `token.json` (sudah diabaikan `.gitignore`).

## Cara pakai Blender

| Aksi | Hasil |
|---|---|
| **🟠 Mulai Blender** | Membuka Blender dengan auto-save aktif |
| Menu ▾ → **Project baru…** | Membuat `Documents\Mahakarya3D\<nama>\<nama>.blend`, langsung terbuka di Blender |
| Menu ▾ → **Edit file .blend yang dipilih** | Mengunduh file dari Drive ke folder kerja lalu membukanya; hasil simpan memperbarui file yang sama di Drive |
| **📂 Folder Kerja** | Membuka folder kerja di Explorer |

Auto-save bisa dimatikan di **⚙ Pengaturan**. Saat Blender ditutup, sisa perubahan langsung dikirim.

## Kontrol viewer 3D

Klik kiri putar · Shift+klik geser · Scroll zoom · **F** fokus · **W A S D** terbang · **E/Q** naik-turun · klik kanan tahan: lihat sekeliling · **Shift** ngebut.

## Menjalankan dari source (developer)

Butuh Python 3.12.

```bash
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
python main.py
```

Tes (tanpa layar & tanpa OpenGL):

```bash
set MAHAKARYA_NO_GL=1
set QT_QPA_PLATFORM=offscreen
python tests/test_new_features.py
python tests/test_ui_headless.py
python tests/test_drive_mock.py
```

## Membuat installer sendiri

- **Otomatis di GitHub**: `git tag v1.1.0` lalu `git push origin v1.1.0`. GitHub Actions membuat `Mahakarya3D-Setup.exe` dan melampirkannya di Releases.
- **Di PC sendiri**: jalankan `build_installer.bat` (butuh Python 3.12 dan [Inno Setup 6](https://jrsoftware.org/isdl.php)). Hasil: `dist-installer\Mahakarya3D-Setup.exe`. Jika `credentials.json` ada di folder proyek, file itu ikut dibundel ke installer lokalmu (jangan dibagikan ke orang lain).

## Struktur proyek

```
main.py                 titik masuk aplikasi
app/
  ui.py                 jendela utama (Drive, folder, Blender, sinkron)
  drive.py              klien Google Drive + cache
  sync.py               sinkron folder kerja -> Drive
  loader.py             pemuat model 3D + konversi Blender + Load Texture
  viewport.py renderer.py camera.py   viewer 3D (OpenGL)
  widgets.py theme.py bg.py config.py
scripts/
  blender_to_glb.py     konversi .blend/.fbx/.dae -> .glb (dalam Blender)
  blender_live.py       project baru + auto-save (dalam Blender)
installer/mahakarya3d.iss   skrip Inno Setup
mahakarya3d.spec        konfigurasi PyInstaller
.github/workflows/build.yml build installer otomatis
tests/                  tes otomatis
```

## Lisensi

[MIT](LICENSE)
