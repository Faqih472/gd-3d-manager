"""Tes UI tanpa layar & tanpa OpenGL: Drive palsu -> navigasi, pratinjau, upload, download, backup otomatis.

Jalankan:  MAHAKARYA_NO_GL=1 QT_QPA_PLATFORM=offscreen python tests/test_ui_headless.py
"""
import os
import sys
import tempfile
import time
from pathlib import Path

os.environ.setdefault("MAHAKARYA_NO_GL", "1")
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(Path(__file__).parent))

from PySide6.QtWidgets import QApplication  # noqa: E402

import test_drive_mock as fake  # noqa: E402
from app import config, drive  # noqa: E402
from app.theme import apply_theme  # noqa: E402

tmp = Path(tempfile.mkdtemp())
config.APP_DIR = tmp / "appdir"
config.CACHE_DIR = config.APP_DIR / "cache"
config.SETTINGS_FILE = config.APP_DIR / "settings.json"
config.SYNC_STATE_FILE = config.APP_DIR / "sync_state.json"
config.ensure_dirs()
from app import sync as sync_mod  # noqa: E402
from app.ui import MainWindow  # noqa: E402


def wait(app, cond, timeout=15.0):
    t = time.time()
    while time.time() - t < timeout:
        app.processEvents()
        if cond():
            return True
        time.sleep(0.02)
    return False


def _ensure_model():
    p = ROOT / "tests" / "test_model.glb"
    if not p.exists():
        sys.path.insert(0, str(ROOT / "tests"))
        import render_test
        render_test.make_test_glb(p)


def main():
    app = QApplication([])
    apply_theme(app)

    svc = fake.FakeSvc()
    drive.MediaIoBaseDownload = fake.FakeDL
    fake.FakeDL.store = svc.store
    client = drive.DriveClient(service_factory=lambda: svc)

    _ensure_model()
    glb_bytes = (ROOT / "tests" / "test_model.glb").read_bytes()
    chars = client.mkdir("Karakter", "root")
    props = client.mkdir("Props", "root")
    env = client.mkdir("Environment", "root")
    client.mkdir("Sci-Fi", props.id)
    svc.files().create(body={"name": "meja_kayu.glb", "parents": [props.id]}, media_body=_Media(glb_bytes)).execute()
    svc.files().create(body={"name": "budi_final.glb", "parents": [chars.id]}, media_body=_Media(glb_bytes)).execute()
    svc.files().create(body={"name": "catatan.txt", "parents": [chars.id]}, media_body=_Media(b"hi")).execute()

    s = config.Settings(config.SETTINGS_FILE)
    win = MainWindow(s)
    win.client = client
    win.stack.setCurrentIndex(1)
    win._reset_tree()
    win.show()

    assert wait(app, lambda: win.table.topLevelItemCount() == 3), "root harus punya 3 folder"
    names = [win.table.topLevelItem(i).item.name for i in range(3)]
    assert names == ["Environment", "Karakter", "Props"], names

    # pohon folder lazy
    root = win.tree.topLevelItem(0)
    root.setExpanded(True)
    assert wait(app, lambda: root.childCount() == 3 and root.child(0).text(0) != "…")

    # navigasi: klik dobel folder Props
    props_row = next(win.table.topLevelItem(i) for i in range(3) if win.table.topLevelItem(i).item.name == "Props")
    win._row_double(props_row, 0)
    assert wait(app, lambda: win.table.topLevelItemCount() == 2), "Props: 1 subfolder + 1 file"
    assert "Props" in win.crumbs.text()

    # pratinjau model (download dari Drive palsu -> load -> viewport)
    glb_row = next(win.table.topLevelItem(i) for i in range(2) if win.table.topLevelItem(i).item.name.endswith(".glb"))
    glb_row.setSelected(True)
    win._row_clicked(glb_row, 0)
    assert wait(app, lambda: win.viewport.model is not None), "model harus tampil"
    print("preview OK ->", win.viewport.text())

    # upload file lokal ke folder aktif
    up = tmp / "naga.glb"
    up.write_bytes(glb_bytes)
    win.upload_paths([str(up)])
    assert wait(app, lambda: win.table.topLevelItemCount() == 3), "file hasil upload harus muncul"

    # download
    item = next(win.table.topLevelItem(i).item for i in range(3) if win.table.topLevelItem(i).item.name == "naga.glb")
    out = tmp / "dl"
    out.mkdir()
    client.download_file(item, out / "naga.glb")
    assert (out / "naga.glb").read_bytes() == glb_bytes

    # backup otomatis (folder lokal -> Drive), lewat UI
    watch = tmp / "kerja_blender"
    (watch / "textures").mkdir(parents=True)
    (watch / "robot.blend").write_bytes(b"BLEND" * 100)
    (watch / "textures" / "robot_diff.png").write_bytes(b"PNG" * 50)
    (watch / "robot.blend1").write_bytes(b"abaikan")           # backup Blender -> harus diabaikan
    old = time.time() - 60
    for p in watch.rglob("*"):
        if p.is_file():
            os.utime(p, (old, old))
    s.set(sync_enabled=True, sync_dir=str(watch), sync_dest_id=env.id, sync_dest_name="Environment")
    ch = sync_mod.scan_changes(watch, env.id)
    assert sorted(r for _, r, _ in ch) == ["robot.blend", "textures/robot_diff.png"], ch
    win._sync_tick()
    assert wait(app, lambda: not win._sync_busy and client.find_child("robot.blend", env.id) is not None)
    assert client.find_child("textures", env.id) is not None
    assert sync_mod.scan_changes(watch, env.id) == [], "tidak ada perubahan baru setelah backup"
    # file berubah -> terdeteksi lagi
    (watch / "robot.blend").write_bytes(b"BLEND2" * 100)
    os.utime(watch / "robot.blend", (old + 5, old + 5))
    assert [r for _, r, _ in sync_mod.scan_changes(watch, env.id)] == ["robot.blend"]

    # pencarian
    win.search.setText("budi")
    win.do_search()
    assert wait(app, lambda: win.table.topLevelItemCount() == 1)
    assert "Hasil" in win.crumbs.text()

    win.search.clear()
    win.navigate([("root", "My Drive")])
    wait(app, lambda: win.table.topLevelItemCount() == 3)
    win.resize(1480, 880)
    app.processEvents()
    win.grab().save(str(Path(__file__).parent / "ui_main.png"))
    print("UI HEADLESS OK")


class _Media:
    def __init__(self, data):
        self.data = data

    def getbytes(self, a, b):
        return self.data

    def size(self):
        return len(self.data)


if __name__ == "__main__":
    main()
