"""Dijalankan DI DALAM Blender (mode GUI) oleh Mahakarya3D.

  Project baru : blender --python blender_live.py -- D:/.../Nama/Nama.blend
  Buka project : blender file.blend --python blender_live.py

Fungsi: (1) menyimpan project baru ke lokasi workspace, (2) auto-save berkala
supaya perubahan langsung terkirim ke Google Drive oleh aplikasi.
Interval auto-save (detik) diatur lewat env MAHAKARYA_AUTOSAVE (0 = mati).
"""
import os
import sys

import bpy

args = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
if args:
    target = args[0]
    os.makedirs(os.path.dirname(target), exist_ok=True)
    if not bpy.data.filepath:
        bpy.ops.wm.save_as_mainfile(filepath=target)

try:
    INTERVAL = float(os.environ.get("MAHAKARYA_AUTOSAVE", "30"))
except ValueError:
    INTERVAL = 30.0


def _autosave():
    try:
        if bpy.data.filepath and bpy.data.is_dirty:
            bpy.ops.wm.save_mainfile()
    except Exception:
        pass  # sedang di operasi modal; coba lagi di putaran berikutnya
    return INTERVAL


if INTERVAL > 0:
    bpy.app.timers.register(_autosave, first_interval=INTERVAL, persistent=True)
