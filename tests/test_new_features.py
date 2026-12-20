"""Tes fitur baru: sembunyikan folder, folder kerja otomatis, Blender (palsu), sinkron realtime.

Jalankan:  MAHAKARYA_NO_GL=1 QT_QPA_PLATFORM=offscreen python tests/test_new_features.py
"""
import os
import stat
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
config.WORKSPACE_DIR = tmp / "Mahakarya3D"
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


def main():
    app = QApplication([])
    apply_theme(app)
    svc = fake.FakeSvc()
    drive.MediaIoBaseDownload = fake.FakeDL
    fake.FakeDL.store = svc.store
    client = drive.DriveClient(service_factory=lambda: svc)
    client.mkdir("Karakter", "root")
    client.mkdir("Sampah Lama", "root")
    client.mkdir("Props", "root")

    s = config.Settings(config.SETTINGS_FILE)
    win = MainWindow(s)
    win.client = client
    win.stack.setCurrentIndex(1)
    win._reset_tree()
    win._ensure_workspace()
    win.show()

    # 1) folder kerja + folder Drive dibuat otomatis, sinkron aktif
    assert wait(app, lambda: s.get("sync_dest_id")), "workspace Drive harus dibuat otomatis"
    assert s.get("sync_enabled") is True
    assert config.WORKSPACE_DIR.is_dir()
    assert s.get("sync_dest_name") == "Mahakarya3D"
    ws_id = s.get("sync_dest_id")

    # 2) sembunyikan folder (tabel + pohon)
    assert wait(app, lambda: any(win.table.topLevelItem(i).item.name == "Sampah Lama"
                                 for i in range(win.table.topLevelItemCount())))
    root = win.tree.topLevelItem(0)
    root.setExpanded(True)
    assert wait(app, lambda: root.childCount() >= 4 and root.child(0).text(0) != "…")
    sampah = next(win.table.topLevelItem(i).item for i in range(win.table.topLevelItemCount())
                  if win.table.topLevelItem(i).item.name == "Sampah Lama")
    win._set_hidden(sampah.id, sampah.name, True, "root")
    assert wait(app, lambda: all(win.table.topLevelItem(i).item.name != "Sampah Lama"
                                 for i in range(win.table.topLevelItemCount())))
    assert wait(app, lambda: all("Sampah Lama" not in root.child(i).text(0) for i in range(root.childCount())))
    assert sampah.id in s.get("hidden_folders")

    # tampilkan folder tersembunyi lewat checkbox
    win.chk_hidden.setChecked(True)
    assert wait(app, lambda: any(win.table.topLevelItem(i).item.name == "Sampah Lama"
                                 for i in range(win.table.topLevelItemCount())))
    root = win.tree.topLevelItem(0)
    root.setExpanded(True)
    assert wait(app, lambda: any("🙈" in root.child(i).text(0) for i in range(root.childCount())))
    # tampilkan kembali permanen
    win._set_hidden(sampah.id, sampah.name, False, "root")
    win.chk_hidden.setChecked(False)
    assert wait(app, lambda: any(win.table.topLevelItem(i).item.name == "Sampah Lama"
                                 for i in range(win.table.topLevelItemCount())))
    assert not s.get("hidden_folders")
    print("hide/unhide OK")

    # 3) Mulai Blender (Blender palsu = skrip Python yang mencatat argumennya)
    log = tmp / "blender_args.txt"
    fakeb = tmp / ("fake_blender.bat" if os.name == "nt" else "fake_blender.sh")
    if os.name == "nt":
        fakeb.write_text(f'@echo off\r\necho %* > "{log}"\r\n')
    else:
        fakeb.write_text(f'#!/bin/sh\necho "$@" > "{log}"\necho "AUTOSAVE=$MAHAKARYA_AUTOSAVE" >> "{log}"\n')
        fakeb.chmod(fakeb.stat().st_mode | stat.S_IEXEC)
    s.set(blender_path=str(fakeb))
    proj = config.WORKSPACE_DIR / "Robot" / "Robot.blend"
    win.start_blender(new_project=proj)
    assert wait(app, lambda: log.exists() and "AUTOSAVE" in log.read_text() if os.name != "nt" else log.exists())
    txt = log.read_text()
    assert "blender_live.py" in txt and "Robot.blend" in txt and "--" in txt, txt
    if os.name != "nt":
        assert "AUTOSAVE=30" in txt
    assert wait(app, lambda: not win._blender_procs or not win._check_blender() and not win._blender_procs, 6)
    print("start Blender OK")

    # 4) simpan di Blender -> otomatis sampai ke Drive (realtime)
    proj.parent.mkdir(parents=True, exist_ok=True)
    proj.write_bytes(b"BLEND" * 200)
    old = time.time() - 10
    os.utime(proj, (old, old))
    win._sync_tick()
    assert wait(app, lambda: not win._sync_busy and client.find_child("Robot", ws_id) is not None)
    folder = client.find_child("Robot", ws_id)
    assert client.find_child("Robot.blend", folder.id) is not None
    # simpan lagi (Ctrl+S) -> file di Drive diperbarui, bukan duplikat
    proj.write_bytes(b"BLEND2" * 300)
    new = time.time() - 5
    os.utime(proj, (new, new))
    win._sync_tick()
    assert wait(app, lambda: not win._sync_busy and
                client.find_child("Robot.blend", folder.id).size == len(b"BLEND2" * 300))
    names = [i.name for i in client.list_children(folder.id)]
    assert names.count("Robot.blend") == 1, names
    print("realtime sync OK")

    # 5) mark_synced: file hasil unduhan tidak diupload ulang
    dl = config.WORKSPACE_DIR / "Dari Drive" / "x.blend"
    dl.parent.mkdir(parents=True, exist_ok=True)
    dl.write_bytes(b"x" * 10)
    os.utime(dl, (old, old))
    sync_mod.mark_synced(config.WORKSPACE_DIR, ws_id, dl)
    assert all(r != "Dari Drive/x.blend" for _, r, _ in sync_mod.scan_changes(config.WORKSPACE_DIR, ws_id))
    print("NEW FEATURES OK")


if __name__ == "__main__":
    main()
