"""Klien Google Drive: login OAuth, daftar folder, upload, download (rekursif), cache."""
import json
import mimetypes
import os
import threading
from dataclasses import dataclass
from pathlib import Path

from google.auth.transport.requests import Request
from google.oauth2.credentials import Credentials
from google_auth_oauthlib.flow import InstalledAppFlow
from googleapiclient.discovery import build
from googleapiclient.http import MediaFileUpload, MediaIoBaseDownload

from . import config

FOLDER_MIME = "application/vnd.google-apps.folder"
SHORTCUT_MIME = "application/vnd.google-apps.shortcut"
GOOGLE_APPS_PREFIX = "application/vnd.google-apps."
CHUNK = 8 * 1024 * 1024
FIELDS = "id,name,mimeType,size,modifiedTime,md5Checksum,parents,shortcutDetails(targetId,targetMimeType)"

mimetypes.add_type("model/gltf-binary", ".glb")
mimetypes.add_type("model/gltf+json", ".gltf")
mimetypes.add_type("application/x-blender", ".blend")


@dataclass
class DriveItem:
    id: str
    name: str
    mime: str
    size: int = 0
    modified: str = ""
    md5: str = ""
    parent: str = ""

    @property
    def is_folder(self):
        return self.mime == FOLDER_MIME

    @property
    def is_google_doc(self):
        return self.mime.startswith(GOOGLE_APPS_PREFIX) and not self.is_folder

    @property
    def ext(self):
        return Path(self.name).suffix.lower()


def _q(text):
    return text.replace("\\", "\\\\").replace("'", "\\'")


def _to_item(f) -> DriveItem:
    mime, fid = f.get("mimeType", ""), f["id"]
    if mime == SHORTCUT_MIME and f.get("shortcutDetails"):
        fid = f["shortcutDetails"].get("targetId", fid)
        mime = f["shortcutDetails"].get("targetMimeType", mime)
    parents = f.get("parents") or [""]
    return DriveItem(
        id=fid, name=f.get("name", ""), mime=mime, size=int(f.get("size") or 0),
        modified=f.get("modifiedTime", ""), md5=f.get("md5Checksum", ""), parent=parents[0],
    )


# --------------------------------------------------------------------- Login
def load_credentials():
    """Kembalikan kredensial tersimpan (refresh otomatis) atau None."""
    if not config.TOKEN_FILE.exists():
        return None
    try:
        creds = Credentials.from_authorized_user_file(str(config.TOKEN_FILE), config.SCOPES)
    except Exception:
        return None
    if creds.valid:
        return creds
    if creds.expired and creds.refresh_token:
        try:
            creds.refresh(Request())
            config.TOKEN_FILE.write_text(creds.to_json(), encoding="utf-8")
            return creds
        except Exception:
            return None
    return None


def login_interactive(email_hint=""):
    """Buka browser untuk login Google. Blocking -> jalankan di thread."""
    if not config.CLIENT_FILE.exists():
        raise RuntimeError("File credentials.json belum dipasang. Ikuti panduan setup Google.")
    flow = InstalledAppFlow.from_client_secrets_file(str(config.CLIENT_FILE), config.SCOPES)
    kwargs = {"login_hint": email_hint} if email_hint else {}
    creds = flow.run_local_server(port=0, prompt="consent", **kwargs)
    config.ensure_dirs()
    config.TOKEN_FILE.write_text(creds.to_json(), encoding="utf-8")
    return creds


def logout():
    try:
        config.TOKEN_FILE.unlink()
    except FileNotFoundError:
        pass


# -------------------------------------------------------------------- Klien
class DriveClient:
    def __init__(self, creds=None, service_factory=None):
        self._creds = creds
        self._factory = service_factory  # untuk tes (mock)
        self._local = threading.local()

    @property
    def svc(self):
        s = getattr(self._local, "svc", None)
        if s is None:
            if self._factory:
                s = self._factory()
            else:
                s = build("drive", "v3", credentials=self._creds, cache_discovery=False)
            self._local.svc = s
        return s

    def _files(self):
        return self.svc.files()

    def whoami(self):
        u = self.svc.about().get(fields="user(emailAddress,displayName)").execute(num_retries=3)["user"]
        return u.get("emailAddress", ""), u.get("displayName", "")

    # --- baca ---
    def list_children(self, parent_id, folders_only=False):
        q = f"'{parent_id}' in parents and trashed=false"
        if folders_only:
            q += f" and mimeType='{FOLDER_MIME}'"
        items, token = [], None
        while True:
            r = self._files().list(
                q=q, pageSize=1000, pageToken=token, orderBy="folder,name_natural",
                fields=f"nextPageToken,files({FIELDS})", supportsAllDrives=True,
                includeItemsFromAllDrives=True,
            ).execute(num_retries=3)
            items += [_to_item(f) for f in r.get("files", [])]
            token = r.get("nextPageToken")
            if not token:
                break
        if folders_only:
            items = [i for i in items if i.is_folder]
        items.sort(key=lambda i: (not i.is_folder, i.name.lower()))
        return items

    def search(self, text, limit=200):
        q = f"name contains '{_q(text)}' and trashed=false"
        r = self._files().list(
            q=q, pageSize=min(limit, 1000), fields=f"files({FIELDS})", supportsAllDrives=True,
            includeItemsFromAllDrives=True, orderBy="folder,name_natural",
        ).execute(num_retries=3)
        return [_to_item(f) for f in r.get("files", [])]

    def find_child(self, name, parent_id):
        q = f"name='{_q(name)}' and '{parent_id}' in parents and trashed=false"
        r = self._files().list(
            q=q, pageSize=5, fields=f"files({FIELDS})", supportsAllDrives=True, includeItemsFromAllDrives=True,
        ).execute(num_retries=3)
        files = r.get("files", [])
        return _to_item(files[0]) if files else None

    # --- ubah ---
    def mkdir(self, name, parent_id):
        body = {"name": name, "mimeType": FOLDER_MIME, "parents": [parent_id]}
        return _to_item(self._files().create(body=body, fields=FIELDS, supportsAllDrives=True).execute(num_retries=3))

    def ensure_folder(self, name, parent_id):
        found = self.find_child(name, parent_id)
        if found and found.is_folder:
            return found
        return self.mkdir(name, parent_id)

    def ensure_path(self, parts, parent_id):
        for part in parts:
            parent_id = self.ensure_folder(part, parent_id).id
        return parent_id

    def rename(self, file_id, new_name):
        self._files().update(fileId=file_id, body={"name": new_name}, fields="id", supportsAllDrives=True).execute(num_retries=3)

    def trash(self, file_id):
        self._files().update(fileId=file_id, body={"trashed": True}, fields="id", supportsAllDrives=True).execute(num_retries=3)

    # --- upload ---
    def upload_file(self, local_path, parent_id, progress=None):
        local_path = Path(local_path)
        size = local_path.stat().st_size
        mt = mimetypes.guess_type(local_path.name)[0] or "application/octet-stream"
        media = MediaFileUpload(str(local_path), mimetype=mt, resumable=size > 0, chunksize=CHUNK)
        existing = self.find_child(local_path.name, parent_id)
        if existing and not existing.is_folder:  # nama sama -> perbarui isi (Drive menyimpan riwayat versi)
            req = self._files().update(fileId=existing.id, media_body=media, fields=FIELDS, supportsAllDrives=True)
        else:
            body = {"name": local_path.name, "parents": [parent_id]}
            req = self._files().create(body=body, media_body=media, fields=FIELDS, supportsAllDrives=True)
        if size == 0:
            return _to_item(req.execute(num_retries=3))
        resp = None
        while resp is None:
            status, resp = req.next_chunk(num_retries=3)
            if status and progress:
                progress(status.progress())
        if progress:
            progress(1.0)
        return _to_item(resp)

    def upload_tree(self, local_dir, parent_id, progress=None):
        """Upload folder beserta isinya (struktur sama persis)."""
        local_dir = Path(local_dir)
        files = [p for p in local_dir.rglob("*") if p.is_file()]
        total = sum(p.stat().st_size for p in files) or 1
        done = 0
        root = self.ensure_folder(local_dir.name, parent_id)
        cache = {(): root.id}
        for p in sorted(files):
            rel = p.relative_to(local_dir).parts[:-1]
            if rel not in cache:
                pid = root.id
                for i in range(len(rel)):
                    key = rel[: i + 1]
                    if key not in cache:
                        cache[key] = self.ensure_folder(key[-1], pid).id
                    pid = cache[key]
            self.upload_file(p, cache[rel])
            done += p.stat().st_size
            if progress:
                progress(done / total)
        return root

    # --- download ---
    def download_file(self, item: DriveItem, dest: Path, progress=None):
        dest = Path(dest)
        dest.parent.mkdir(parents=True, exist_ok=True)
        if item.is_google_doc:
            raise RuntimeError(f"'{item.name}' adalah dokumen Google (bukan file 3D) dan dilewati.")
        tmp = dest.with_name(dest.name + ".part")
        req = self._files().get_media(fileId=item.id, supportsAllDrives=True)
        with open(tmp, "wb") as fh:
            dl = MediaIoBaseDownload(fh, req, chunksize=CHUNK)
            done = False
            while not done:
                status, done = dl.next_chunk(num_retries=3)
                if status and progress:
                    progress(status.progress())
        os.replace(tmp, dest)
        _write_meta(dest, item)
        if progress:
            progress(1.0)
        return dest

    def download_tree(self, folder: DriveItem, dest_dir: Path, progress=None):
        """Download folder + seluruh isinya ke dest_dir/<nama folder>."""
        files = []

        def walk(fid, rel):
            for it in self.list_children(fid):
                if it.is_folder:
                    walk(it.id, rel / it.name)
                elif not it.is_google_doc:
                    files.append((it, rel / it.name))

        base = Path(dest_dir) / folder.name
        base.mkdir(parents=True, exist_ok=True)
        walk(folder.id, Path())
        total = sum(i.size for i, _ in files) or 1
        done = 0
        for it, rel in files:
            self.download_file(it, base / rel)
            done += it.size
            if progress:
                progress(done / total)
        return base

    def fetch_for_preview(self, item: DriveItem, progress=None):
        """Download file ke cache (+ tekstur/.bin/.mtl di folder yang sama bila perlu).

        Mengembalikan path lokal file utama.
        """
        base = config.CACHE_DIR / "files" / (item.parent or "root")
        main = base / item.name
        if not is_cached(main, item):
            self.download_file(item, main, (lambda f: progress(f * 0.7)) if progress else None)
        if progress:
            progress(0.7)
        if item.ext in config.NEEDS_DEPS:
            self._fetch_deps(item.parent, base, depth=0, budget=[400 * 1024 * 1024])
        if progress:
            progress(1.0)
        return main

    def _fetch_deps(self, folder_id, dest, depth, budget):
        if not folder_id:
            return
        for it in self.list_children(folder_id):
            if it.is_folder:
                if depth < 2:
                    self._fetch_deps(it.id, dest / it.name, depth + 1, budget)
            elif it.ext in config.AUX_EXT:
                target = dest / it.name
                if is_cached(target, it):
                    continue
                if budget[0] - it.size < 0:
                    continue
                budget[0] -= it.size
                try:
                    self.download_file(it, target)
                except Exception:
                    pass


# ----------------------------------------------------------------- Cache util
def _meta_path(p: Path):
    return p.with_name(p.name + ".gdmeta")


def _write_meta(p: Path, item: DriveItem):
    try:
        _meta_path(p).write_text(json.dumps({"modified": item.modified, "size": item.size}), encoding="utf-8")
    except Exception:
        pass


def is_cached(p: Path, item: DriveItem):
    if not p.exists():
        return False
    try:
        meta = json.loads(_meta_path(p).read_text(encoding="utf-8"))
        return meta.get("modified") == item.modified and p.stat().st_size == item.size
    except Exception:
        return False


def clear_cache():
    import shutil

    shutil.rmtree(config.CACHE_DIR, ignore_errors=True)
    config.CACHE_DIR.mkdir(parents=True, exist_ok=True)
