"""Konfigurasi, lokasi file, dan pengaturan pengguna Mahakarya3D."""
import json
import shutil
import sys
import threading
from pathlib import Path

APP_NAME = "Mahakarya3D"
APP_VERSION = "1.1.0"

APP_DIR = Path.home() / ".mahakarya3d"
CACHE_DIR = APP_DIR / "cache"
TOKEN_FILE = APP_DIR / "token.json"
CLIENT_FILE = APP_DIR / "credentials.json"
SETTINGS_FILE = APP_DIR / "settings.json"
SYNC_STATE_FILE = APP_DIR / "sync_state.json"

WORKSPACE_DIR = Path.home() / "Documents" / "Mahakarya3D"   # folder kerja Blender (disinkron realtime)
DRIVE_WORKSPACE_NAME = "Mahakarya3D"                        # nama folder tujuan di Google Drive
DEFAULT_EMAIL = ""
SCOPES = ["https://www.googleapis.com/auth/drive"]

# Format yang bisa dibaca langsung oleh viewer
DIRECT_EXT = {".glb", ".gltf", ".obj", ".stl", ".ply", ".off"}
# Format yang diubah dulu ke GLB lewat Blender (jika Blender terdeteksi)
BLENDER_EXT = {".blend", ".fbx", ".dae"}
MODEL_EXT = DIRECT_EXT | BLENDER_EXT
# Format yang butuh file pendamping (tekstur, .bin, .mtl) di folder yang sama
NEEDS_DEPS = {".gltf", ".obj", ".blend", ".fbx", ".dae"}
AUX_EXT = {
    ".png", ".jpg", ".jpeg", ".tga", ".bmp", ".tif", ".tiff", ".webp",
    ".exr", ".hdr", ".dds", ".mtl", ".bin",
}
IMAGE_EXT = {".png", ".jpg", ".jpeg", ".tga", ".bmp", ".tif", ".tiff", ".webp"}

# Ekstensi yang ikut di-backup otomatis dari folder lokal
SYNC_EXT = MODEL_EXT | AUX_EXT | {
    ".psd", ".kra", ".spp", ".sbsar", ".zip", ".rar", ".7z", ".blend", ".mp4", ".abc", ".usd",
    ".usdc", ".usdz", ".mat", ".txt", ".pdf",
}

AUTO_PREVIEW_MAX_MB = 60

_DEFAULTS = {
    "root_id": "root",
    "root_name": "My Drive",
    "email": DEFAULT_EMAIL,
    "blender_path": "",
    "blender_autosave": True,
    "hidden_folders": {},
    "sync_enabled": False,
    "sync_dir": "",
    "sync_dest_id": "",
    "sync_dest_name": "",
}


class Settings:
    """Pengaturan sederhana tersimpan sebagai JSON (aman dipakai antar-thread)."""

    def __init__(self, path: Path = SETTINGS_FILE):
        self.path = path
        self._lock = threading.Lock()
        self._data = dict(_DEFAULTS)
        try:
            self._data.update(json.loads(self.path.read_text(encoding="utf-8")))
        except Exception:
            pass

    def get(self, key):
        with self._lock:
            return self._data.get(key, _DEFAULTS.get(key))

    def set(self, **kwargs):
        with self._lock:
            self._data.update(kwargs)
            ensure_dirs()
            self.path.write_text(json.dumps(self._data, indent=2, ensure_ascii=False), encoding="utf-8")


def resource_dir() -> Path:
    """Folder aset aplikasi (scripts/, assets/): aman untuk mode source maupun .exe PyInstaller."""
    return Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parent.parent))


def adopt_bundled_credentials() -> bool:
    """Jika credentials.json ada di samping aplikasi, salin otomatis (sekali) agar tidak perlu dipilih manual."""
    if CLIENT_FILE.exists():
        return False
    bases = [Path(sys.executable).parent if getattr(sys, "frozen", False) else resource_dir(), resource_dir()]
    for base in bases:
        for pat in ("credentials.json", "client_secret*.json", "*client_secret*.json"):
            for f in sorted(base.glob(pat)):
                try:
                    if "installed" in json.loads(f.read_text(encoding="utf-8")):
                        ensure_dirs()
                        shutil.copyfile(f, CLIENT_FILE)
                        return True
                except Exception:
                    continue
    return False


def ensure_dirs():
    APP_DIR.mkdir(parents=True, exist_ok=True)
    CACHE_DIR.mkdir(parents=True, exist_ok=True)
