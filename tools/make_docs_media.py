"""Merekam gambar & GIF dokumentasi dari APLIKASI ASLI (Drive palsu berisi data contoh).

Linux:    xvfb-run -a -s "-screen 0 1600x1000x24" python tools/make_docs_media.py
Windows:  python tools/make_docs_media.py   (resolusi layar >= 1600x1000)
Hasil:    docs/media/*.png, *.gif
"""
import math
import os
import stat
import subprocess
import sys
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT), str(ROOT / "tests"), str(ROOT / "tools")]
OUT = ROOT / "docs" / "media"
OUT.mkdir(parents=True, exist_ok=True)

from PIL import Image, ImageDraw, ImageFont  # noqa: E402
from PySide6.QtCore import QPoint, QTimer  # noqa: E402
from PySide6.QtGui import QImage, QSurfaceFormat  # noqa: E402
from PySide6.QtWidgets import QApplication, QPushButton  # noqa: E402

import demo_models  # noqa: E402
import test_drive_mock as fake  # noqa: E402
from app import config, drive, loader  # noqa: E402
from app.theme import apply_theme  # noqa: E402

tmp = Path(tempfile.mkdtemp())
config.APP_DIR = tmp / "appdir"
config.CACHE_DIR = config.APP_DIR / "cache"
config.SETTINGS_FILE = config.APP_DIR / "settings.json"
config.SYNC_STATE_FILE = config.APP_DIR / "sync_state.json"
config.CLIENT_FILE = config.APP_DIR / "credentials.json"
config.WORKSPACE_DIR = tmp / "Documents" / "Mahakarya3D"
config.ensure_dirs()
from app.ui import MainWindow  # noqa: E402

DEMO = demo_models.build_all(tmp / "demo")


class Media:
    def __init__(self, b):
        self.b = b

    def getbytes(self, a, n):
        return self.b[a:a + n]

    def size(self):
        return len(self.b)


def font(size, bold=True):
    try:
        f = subprocess.run(["fc-match", "-f", "%{file}", "Noto Sans:bold" if bold else "Noto Sans"],
                           capture_output=True, text=True).stdout
        return ImageFont.truetype(f, size)
    except Exception:
        return ImageFont.load_default()


def pump(app, secs=0.3):
    t = time.time()
    while time.time() - t < secs:
        app.processEvents()
        time.sleep(0.01)


def wait(app, cond, timeout=20.0):
    t = time.time()
    while time.time() - t < timeout:
        app.processEvents()
        if cond():
            return True
        time.sleep(0.02)
    raise TimeoutError("kondisi tidak terpenuhi")


def to_pil(qimg: QImage) -> Image.Image:
    q = qimg.convertToFormat(QImage.Format_RGBA8888)
    return Image.frombuffer("RGBA", (q.width(), q.height()), bytes(q.constBits()), "raw", "RGBA", 0, 1).convert("RGB")


def shot(app, x, y, w, h):
    return to_pil(app.primaryScreen().grabWindow(0, x, y, w, h).toImage())


def caption(img, text, num=None):
    """Tambahkan strip keterangan DI BAWAH gambar (tidak menutupi UI)."""
    W, H = img.size
    out = Image.new("RGB", (W, H + 64), (10, 12, 20))
    out.paste(img, (0, 0))
    d = ImageDraw.Draw(out)
    cy = H + 32
    x = 22
    if num:
        d.ellipse((x, cy - 18, x + 36, cy + 18), fill=(255, 150, 40))
        d.text((x + 18, cy + 1), str(num), font=font(21), fill=(20, 14, 6), anchor="mm")
        x += 54
    d.text((x, cy), text, font=font(24), fill=(240, 243, 250), anchor="lm")
    return out


def save_gif(frames, durations, name, width=None):
    fr = []
    for f in frames:
        if width and f.width != width:
            f = f.resize((width, round(f.height * width / f.width)), Image.LANCZOS)
        fr.append(f.convert("RGB"))
    # satu palet global dari beberapa frame -> warna konsisten, tanpa banding/kedip
    step = max(1, len(fr) // 8)
    sample = fr[::step][:8]
    sheet = Image.new("RGB", (sample[0].width, sum(f.height for f in sample)))
    yy = 0
    for f in sample:
        sheet.paste(f, (0, yy))
        yy += f.height
    pal = sheet.quantize(colors=255, method=Image.MEDIANCUT, dither=Image.NONE)
    q = [f.quantize(palette=pal, dither=Image.FLOYDSTEINBERG) for f in fr]
    q[0].save(OUT / name, save_all=True, append_images=q[1:], duration=durations, loop=0, optimize=False, disposal=1)
    print(name, round((OUT / name).stat().st_size / 1024), "KB,", len(fr), "frame")


def main():
    fmt = QSurfaceFormat()
    fmt.setVersion(3, 3)
    fmt.setProfile(QSurfaceFormat.CoreProfile)
    fmt.setDepthBufferSize(24)
    fmt.setSamples(4)
    QSurfaceFormat.setDefaultFormat(fmt)
    app = QApplication([])
    apply_theme(app)

    svc = fake.FakeSvc()
    drive.MediaIoBaseDownload = fake.FakeDL
    fake.FakeDL.store = svc.store
    client = drive.DriveClient(service_factory=lambda: svc)

    def put(name, parent, data):
        svc.files().create(body={"name": name, "parents": [parent]}, media_body=Media(data)).execute()

    ids = {n: client.mkdir(n, "root").id for n in
           ["Karakter", "Props", "Environment", "Material & Tekstur", "Referensi", "Sampah Lama", "Proyek Lama 2022"]}
    for n in ("Sci-Fi", "Alam"):
        client.mkdir(n, ids["Props"])
    put("robot_scifi.glb", ids["Karakter"], (DEMO / "robot_scifi.glb").read_bytes())
    put("naga_final.blend", ids["Karakter"], b"BLENDER" * 4000)
    put("budi_rigging.blend", ids["Karakter"], b"BLENDER" * 9000)
    put("catatan_karakter.txt", ids["Karakter"], b"catatan")
    for n in ("meja_kayu", "peti_kayu", "pohon_lowpoly", "kristal_ajaib"):
        put(f"{n}.glb", ids["Props"], (DEMO / f"{n}.glb").read_bytes())
    for i, d in enumerate(svc.store.values()):
        d["modifiedTime"] = f"2026-12-{10 + i % 11:02d}T{8 + i % 12:02d}:{(i * 7) % 60:02d}:00Z"

    def patch_dates():
        for i, d in enumerate(svc.store.values()):
            if d["modifiedTime"].startswith("2026-01-01") or d["modifiedTime"].startswith("2026-12-2"):
                d["modifiedTime"] = f"2026-12-{10 + i % 11:02d}T{8 + i % 12:02d}:{(i * 7) % 60:02d}:00Z"

    s = config.Settings(config.SETTINGS_FILE)
    win = MainWindow(s)
    win.resize(1480, 880)
    win.move(0, 0)
    win.show()
    pump(app, 0.8)
    G = lambda: win.mapToGlobal(QPoint(0, 0))  # noqa: E731

    # ---- login (halaman pertama kali)
    g = G()
    login = shot(app, g.x() + 380, g.y() + 130, 720, 520)
    login.save(OUT / "login.png")

    # ---- masuk
    win.client = client
    win.stack.setCurrentIndex(1)
    win.account_lbl.setText("👤 kamu@gmail.com")
    win._reset_tree()
    win._set_live("online")
    win._ensure_workspace()
    wait(app, lambda: s.get("sync_dest_id"))
    ws_id = s.get("sync_dest_id")
    patch_dates()
    win.refresh()
    pump(app, 0.6)
    wait(app, lambda: win.table.topLevelItemCount() >= 8)
    root = win.tree.topLevelItem(0)
    root.setExpanded(True)
    wait(app, lambda: root.childCount() >= 8 and root.child(0).text(0) != "…")

    def open_folder(name):
        fid = ids[name]
        win.navigate([("root", "My Drive"), (fid, name)])
        wait(app, lambda: win.crumbs.text().endswith(name) and win.table.topLevelItemCount() > 0)
        node = win._tree_nodes.get(fid)
        if node:
            win.tree.setCurrentItem(node)
        pump(app, 0.3)

    def select(fname):
        for i in range(win.table.topLevelItemCount()):
            row = win.table.topLevelItem(i)
            if row.item.name == fname:
                win.table.clearSelection()
                row.setSelected(True)
                win._row_clicked(row, 0)
                return
        raise KeyError(fname)

    def settle_model(timeout=25):
        wait(app, lambda: win.viewport.model is not None, timeout)
        pump(app, 0.8)

    # ---- HERO: robot di viewer
    open_folder("Karakter")
    select("robot_scifi.glb")
    settle_model()
    g = G()
    hero = shot(app, g.x(), g.y(), win.width(), win.height())
    hero.save(OUT / "hero.png")
    print("hero ok", win.viewport.mapToGlobal(QPoint(0, 0)).x() - g.x(), win.viewport.mapToGlobal(QPoint(0, 0)).y() - g.y(),
          win.viewport.width(), win.viewport.height())
    scenes(app, win, s, client, ids, ws_id, open_folder, select, settle_model, G, patch_dates)


RIGHT = (708, 56, 772, 680)     # bar viewer + viewport
LEFT = (0, 56, 712, 680)        # pohon folder + daftar file


def scenes(app, win, s, client, ids, ws_id, open_folder, select, settle_model, G, patch_dates):
    def win_shot(region=None):
        g = G()
        x, y, w, h = region or (0, 0, win.width(), win.height())
        return shot(app, g.x() + x, g.y() + y, w, h)

    def left_compact():
        g = G()
        a = shot(app, g.x(), g.y() + 56, 712, 300)
        cp = win.chk_hidden.mapTo(win, QPoint(0, 0))
        b = shot(app, g.x(), g.y() + cp.y() - 8, 712, win.chk_hidden.height() + 16)
        out = Image.new("RGB", (712, a.height + b.height))
        out.paste(a, (0, 0))
        out.paste(b, (0, a.height))
        return out

    def box_button(img, text, region, color=(255, 150, 40)):
        for b in win.findChildren(QPushButton):
            if text in b.text():
                p = b.mapTo(win, QPoint(0, 0))
                x, y = p.x() - region[0], p.y() - region[1]
                d = ImageDraw.Draw(img)
                d.rounded_rectangle((x - 5, y - 5, x + b.width() + 5, y + b.height() + 5), 9, outline=color, width=4)
        return img

    # ================= 1) putar model 3D
    vp = win.viewport
    base, dist0 = vp.cam.yaw, vp.cam.dist
    vp.cam.dist = dist0 * 0.82
    frames = []
    N = 30
    vp_region = (717, 94, 753, 642)
    for i in range(N):
        vp.cam.yaw = base + 2 * math.pi * i / N
        vp.update()
        pump(app, 0.08)
        frames.append(caption(win_shot(vp_region), "Pratinjau 3D langsung dari Google Drive"))
    vp.cam.yaw, vp.cam.dist = base, dist0
    save_gif(frames, [80] * N, "preview-3d.gif", width=640)

    # ================= 2) sembunyikan folder
    win.navigate([("root", "My Drive")])
    wait(app, lambda: win.table.topLevelItemCount() >= 8)
    root = win.tree.topLevelItem(0)
    win.tree.setCurrentItem(root)
    pump(app, 0.4)
    f_all = caption(left_compact(), "Folder lama bikin daftar berantakan")

    node = win._tree_nodes[ids["Sampah Lama"]]
    win.tree.setCurrentItem(node)
    pump(app, 0.2)
    pos = win.tree.visualItemRect(node).center()
    holder = {}

    def grab_close():
        holder["img"] = left_compact()
        pop = QApplication.activePopupWidget()
        if pop:
            pop.close()

    QTimer.singleShot(400, grab_close)
    win._tree_menu(pos)
    f_menu = caption(holder["img"], "Klik kanan folder → Sembunyikan", 1)

    for nm in ("Sampah Lama", "Proyek Lama 2022"):
        win._set_hidden(ids[nm], nm, True, "root")
    root = win.tree.topLevelItem(0)
    wait(app, lambda: all("Sampah Lama" not in root.child(i).text(0) and "Proyek Lama" not in root.child(i).text(0)
                          for i in range(root.childCount())) and root.childCount() >= 5)
    wait(app, lambda: all(win.table.topLevelItem(i).item.name not in ("Sampah Lama", "Proyek Lama 2022")
                          for i in range(win.table.topLevelItemCount())))
    pump(app, 0.5)
    f_hidden = caption(left_compact(), "Hilang dari pohon dan daftar", 2)

    win.chk_hidden.setChecked(True)
    pump(app, 0.4)
    root = win.tree.topLevelItem(0)
    wait(app, lambda: any("🙈" in root.child(i).text(0) for i in range(root.childCount())))
    pump(app, 0.5)
    f_show = caption(left_compact(), "Centang “Tampilkan folder tersembunyi”", 3)
    save_gif([f_all, f_menu, f_hidden, f_show], [1700, 2300, 2300, 2700], "hide-folder.gif", width=700)
    for nm in ("Sampah Lama", "Proyek Lama 2022"):
        win._set_hidden(ids[nm], nm, False, "root")
    win.chk_hidden.setChecked(False)
    pump(app, 0.6)

    # ================= 3) Load Texture
    open_folder("Props")
    select("peti_kayu.glb")
    settle_model()
    pump(app, 0.5)
    before = box_button(win_shot(RIGHT), "Load Texture", RIGHT)
    f1 = caption(before, "Tekstur tidak ikut termuat? Muncul petunjuk di pojok")
    f2 = caption(box_button(win_shot(RIGHT), "Load Texture", RIGHT), "Klik Load Texture, lalu pilih gambarnya (kayu.png)", 1)
    n, msg = loader.apply_textures(win.viewport.model, [DEMO / "kayu.png"])
    assert n, msg
    win.viewport.refresh_model()
    pump(app, 0.9)
    f3 = caption(win_shot(RIGHT), "Tekstur langsung terpasang, tanpa buka Blender", 2)
    y0 = win.viewport.cam.yaw
    win.viewport.cam.yaw = y0 + 0.9
    win.viewport.update()
    pump(app, 0.7)
    f4 = caption(win_shot(RIGHT), "Tekstur langsung terpasang, tanpa buka Blender", 2)
    win.viewport.cam.yaw = y0
    save_gif([f1, f2, f3, f4], [2200, 2400, 1600, 2400], "load-texture.gif", width=720)

    # ================= 4) Blender -> sinkron realtime -> Drive
    open_folder("Karakter")
    select("robot_scifi.glb")
    settle_model()
    pump(app, 0.5)
    menu = win.btn_blender.menu()
    gp = win.btn_blender.mapToGlobal(QPoint(0, win.btn_blender.height()))
    menu.popup(gp)
    pump(app, 0.5)
    g_full = (0, 0, win.width(), win.height())
    fb1 = caption(win_shot(g_full), "Klik Mulai Blender atau Project baru", 1)
    menu.close()
    pump(app, 0.3)

    fake_blender = tmp / "fake_blender.sh"
    fake_blender.write_text("#!/bin/sh\nexit 0\n")
    fake_blender.chmod(fake_blender.stat().st_mode | stat.S_IEXEC)
    s.set(blender_path=str(fake_blender))
    win.start_blender()
    pump(app, 0.5)
    fb2 = caption(win_shot(g_full), "Blender terbuka. Kerja seperti biasa, auto-save aktif", 2)

    proj = config.WORKSPACE_DIR / "Kapal Luar Angkasa" / "Kapal Luar Angkasa.blend"
    proj.parent.mkdir(parents=True, exist_ok=True)
    proj.write_bytes(b"BLENDER" * 60000)
    old = time.time() - 10
    os.utime(proj, (old, old))
    orig = client.upload_file

    def slow(*a, **k):
        time.sleep(2.5)
        return orig(*a, **k)

    client.upload_file = slow
    win._sync_tick()
    wait(app, lambda: "Menyinkronkan" in win.live_lbl.text())
    pump(app, 0.6)
    fb3 = caption(win_shot(g_full), "Ctrl+S di Blender → otomatis terkirim ke Google Drive", 3)
    wait(app, lambda: not win._sync_busy, 30)
    client.upload_file = orig
    patch_dates()
    fid = client.find_child("Kapal Luar Angkasa", ws_id).id
    win.navigate([("root", "My Drive"), (ws_id, config.DRIVE_WORKSPACE_NAME), (fid, "Kapal Luar Angkasa")])
    wait(app, lambda: win.table.topLevelItemCount() == 1)
    node = win._tree_nodes.get(ws_id)
    if node:
        win.tree.setCurrentItem(node)
    pump(app, 0.6)
    fb4 = caption(win_shot(g_full), "Langsung muncul di Google Drive, realtime", 4)
    save_gif([fb1, fb2, fb3, fb4], [2300, 2300, 2600, 3000], "blender-sync.gif", width=1180)
    print("SELESAI")


if __name__ == "__main__":
    main()
