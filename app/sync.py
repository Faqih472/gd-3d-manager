"""Backup otomatis: pantau folder lokal (mis. folder kerja Blender) -> Google Drive."""
import json
import os
import time
from pathlib import Path

from . import config

STABLE_SECONDS = 2  # file dianggap selesai ditulis jika tidak berubah selama ini
SKIP_DIRS = {"__pycache__", "node_modules", ".git"}


def _load_state():
    try:
        return json.loads(config.SYNC_STATE_FILE.read_text(encoding="utf-8"))
    except Exception:
        return {}


def _save_state(state):
    config.ensure_dirs()
    config.SYNC_STATE_FILE.write_text(json.dumps(state), encoding="utf-8")


def _key(local_dir, dest_id):
    return f"{Path(local_dir).resolve()}|{dest_id}"


def scan_changes(local_dir, dest_id):
    """Daftar file baru/berubah: [(Path, rel_posix, [mtime, size])]."""
    local_dir = Path(local_dir)
    if not local_dir.is_dir():
        return []
    known = _load_state().get(_key(local_dir, dest_id), {})
    now = time.time()
    out = []
    for dirpath, dirnames, filenames in os.walk(local_dir):
        dirnames[:] = [d for d in dirnames if not d.startswith(".") and d not in SKIP_DIRS]
        for fn in filenames:
            p = Path(dirpath) / fn
            if p.suffix.lower() not in config.SYNC_EXT:
                continue
            try:
                st = p.stat()
            except OSError:
                continue
            if now - st.st_mtime < STABLE_SECONDS:
                continue
            rel = p.relative_to(local_dir).as_posix()
            sig = [int(st.st_mtime), st.st_size]
            if known.get(rel) != sig:
                out.append((p, rel, sig))
    return out


def push_changes(client, local_dir, dest_id, changes, report=None):
    """Upload semua perubahan; status disimpan per file agar bisa dilanjutkan jika gagal."""
    key = _key(local_dir, dest_id)
    folder_ids = {(): dest_id}
    uploaded = 0
    for i, (path, rel, sig) in enumerate(changes):
        parts = tuple(rel.split("/")[:-1])
        pid = dest_id
        for n in range(len(parts)):
            sub = parts[: n + 1]
            if sub not in folder_ids:
                folder_ids[sub] = client.ensure_folder(sub[-1], pid).id
            pid = folder_ids[sub]
        client.upload_file(path, pid)
        state = _load_state()
        state.setdefault(key, {})[rel] = sig
        _save_state(state)
        uploaded += 1
        if report:
            report((i + 1) / len(changes))
    return uploaded


def mark_synced(local_dir, dest_id, path):
    """Tandai file sebagai sudah sinkron (mis. baru diunduh dari Drive) agar tidak diupload ulang."""
    if not dest_id:
        return
    try:
        p = Path(path)
        rel = p.relative_to(Path(local_dir)).as_posix()
        st = p.stat()
    except (OSError, ValueError):
        return
    state = _load_state()
    state.setdefault(_key(local_dir, dest_id), {})[rel] = [int(st.st_mtime), st.st_size]
    _save_state(state)
