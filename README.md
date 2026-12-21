<p align="center">
  <img src="docs/media/banner.png" alt="Mahakarya3D — Google Drive 3D Asset Manager" width="100%">
</p>

<p align="center">
  <b>Kelola, pratinjau, dan edit aset 3D di Google Drive — semuanya dari satu aplikasi.</b>
</p>

<p align="center">
  <a href="../../releases/latest"><img src="https://img.shields.io/badge/⬇_Download-Mahakarya3D--Setup.exe-ff9a2e?style=for-the-badge" alt="Download"></a>
</p>

<p align="center">
  <img src="https://img.shields.io/badge/Windows-10%20%7C%2011-0078d4?logo=windows&logoColor=white" alt="Windows">
  <img src="https://img.shields.io/badge/Python-3.12-3776ab?logo=python&logoColor=white" alt="Python">
  <img src="https://img.shields.io/badge/Qt-PySide6-41cd52?logo=qt&logoColor=white" alt="PySide6">
  <img src="https://img.shields.io/badge/Blender-4.x-f5792a?logo=blender&logoColor=white" alt="Blender">
  <img src="https://img.shields.io/badge/License-MIT-blue" alt="MIT">
</p>

<p align="center">
  <img src="docs/media/hero.png" alt="Tampilan aplikasi Mahakarya3D" width="92%">
</p>
<p align="center"><sub>Semua gambar & GIF di halaman ini direkam dari aplikasi asli (dengan data contoh).</sub></p>

---

## ✨ Fitur

### 🧊 Pratinjau 3D langsung dari Drive
Klik file, modelnya langsung tampil. Tidak perlu download dan buka Blender dulu.
`.glb` `.gltf` `.obj` `.stl` `.ply` langsung · `.blend` `.fbx` `.dae` lewat Blender.

<p align="center"><img src="docs/media/preview-3d.gif" alt="Pratinjau 3D" width="560"></p>

---

### 🟠 Mulai Blender + sinkron realtime ke Google Drive
Satu klik buka Blender. Setiap **Ctrl+S** (atau auto-save 30 detik), file otomatis terkirim ke Drive.
Tidak ada upload manual.

<p align="center"><img src="docs/media/blender-sync.gif" alt="Blender sinkron realtime ke Google Drive" width="900"></p>

<p align="center"><img src="docs/media/alur-sinkron.svg" alt="Alur sinkron" width="900"></p>

| Tombol | Fungsi |
|---|---|
| 🟠 **Mulai Blender** | Buka Blender dengan auto-save aktif |
| ▾ **Project baru…** | Buat `Documents\Mahakarya3D\<nama>\<nama>.blend` lalu langsung terbuka |
| ▾ **Edit file .blend yang dipilih** | Unduh dari Drive, buka di Blender, hasil simpan memperbarui file yang sama |
| 📂 **Folder Kerja** | Buka folder kerja di Explorer |

---

### 🖼 Load Texture
Tekstur tidak ikut termuat? Muncul petunjuk oranye dan tombol **Load Texture** selalu siap. Pilih gambarnya, langsung terpasang.

<p align="center"><img src="docs/media/load-texture.gif" alt="Load Texture" width="640"></p>

> Pilih beberapa gambar sekaligus: dicocokkan ke material lewat nama (`kayu.png` → material `kayu`).
> Pilih satu gambar: dipasang ke semua bagian yang belum bertekstur.

---

### 🙈 Sembunyikan folder yang tidak terpakai
Klik kanan folder → **Sembunyikan**. Hilang dari pohon dan daftar. Mau lihat lagi? Centang **Tampilkan folder tersembunyi**.

<p align="center"><img src="docs/media/hide-folder.gif" alt="Sembunyikan folder" width="560"></p>

---

### Dan lainnya
⬆ Upload file / folder (drag & drop) · ⬇ Download · 🔍 Cari di Drive · ✏ Ganti nama · 🗑 Hapus ke Sampah · 🟢 Indikator online · 🔄 Daftar Drive menyegar sendiri

## 🚀 Mulai dalam 3 langkah

1. **Unduh** [`Mahakarya3D-Setup.exe`](../../releases/latest) lalu install.
2. **Pasang Blender** dari [blender.org](https://www.blender.org/download/) (kalau mau pratinjau `.blend` dan tombol Mulai Blender). Lokasi `blender.exe` dicari otomatis; kalau tidak ketemu, aplikasi minta kamu memilihnya sekali saja.
3. **Login Google** (setup sekali, lihat di bawah). Selesai: folder kerja dan folder Drive `Mahakarya3D` dibuat otomatis.

<details>
<summary><b>🔑 Setup Google Drive (sekali saja, ±5 menit)</b></summary>

<br>

<img src="docs/media/login.png" alt="Halaman login" width="460" align="right">

1. Buka [Google Cloud Console](https://console.cloud.google.com/) → buat **project** baru.
2. **APIs & Services → Library** → cari **Google Drive API** → **Enable**.
3. **OAuth consent screen** → *External* → isi nama & email → tambahkan emailmu di **Test users**.
4. **Credentials → Create credentials → OAuth client ID** → tipe **Desktop app** → **Download JSON**.
5. Di aplikasi klik **Pilih file credentials.json** → **Masuk dengan Google** → izinkan di browser.

**Tips**
- Simpan file itu sebagai `credentials.json` di samping `Mahakarya3D.exe`: dipasang otomatis.
- Diminta login ulang tiap 7 hari? Ubah status consent screen dari *Testing* ke *In production*.
- ⚠ **Jangan pernah** upload `credentials.json` / `client_secret*.json` / `token.json` ke GitHub (sudah diblokir `.gitignore`).

<br clear="right">
</details>

<details>
<summary><b>🎮 Kontrol viewer 3D</b></summary>

<br>

| Aksi | Kontrol |
|---|---|
| Putar | Klik kiri + geser |
| Geser | Shift + klik kiri |
| Zoom | Scroll |
| Fokus ke model | **F** |
| Terbang | **W A S D** · naik/turun **E / Q** · **Shift** ngebut |
| Lihat sekeliling | Klik kanan tahan |

</details>

<details>
<summary><b>🛠 Untuk developer</b></summary>

<br>

**Jalankan dari source** (Python 3.12)

```bash
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
python main.py
```

**Tes otomatis** (tanpa layar dan tanpa OpenGL)

```bash
set MAHAKARYA_NO_GL=1
set QT_QPA_PLATFORM=offscreen
python tests/test_new_features.py
python tests/test_ui_headless.py
python tests/test_drive_mock.py
```

**Bikin installer sendiri**
- Otomatis di GitHub: `git tag v1.1.0` → `git push origin v1.1.0`. GitHub Actions membuat `Mahakarya3D-Setup.exe` di tab Releases.
- Di PC sendiri: jalankan `build_installer.bat` (butuh Python 3.12 + [Inno Setup 6](https://jrsoftware.org/isdl.php)).

**Rekam ulang gambar/GIF README** (butuh layar ≥ 1600×1000)

```bash
python tools/make_docs_media.py
python tools/make_banner.py
```

**Struktur proyek**

```
main.py                    titik masuk
app/
  ui.py                    jendela utama (Drive, folder, Blender, sinkron)
  drive.py  sync.py        klien Google Drive · sinkron folder kerja → Drive
  loader.py                pemuat model 3D, konversi Blender, Load Texture
  viewport.py renderer.py camera.py     viewer 3D (OpenGL)
scripts/
  blender_to_glb.py        .blend/.fbx/.dae → .glb (dijalankan di dalam Blender)
  blender_live.py          project baru + auto-save (dijalankan di dalam Blender)
installer/mahakarya3d.iss  skrip Inno Setup
.github/workflows/         build installer otomatis
tools/  tests/  docs/media/
```

</details>

## 📄 Lisensi

[MIT](LICENSE) © Faqih472
