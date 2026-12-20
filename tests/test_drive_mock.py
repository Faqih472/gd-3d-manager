"""Tes logika Drive dengan Drive palsu (in-memory) — tanpa internet / akun Google."""
import re
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from app import config, drive  # noqa: E402


class FakeReq:
    def __init__(self, fn):
        self.fn = fn

    def execute(self, num_retries=0):
        return self.fn()

    def next_chunk(self, num_retries=0):
        return None, self.fn()


class FakeFiles:
    def __init__(self, store):
        self.s = store  # id -> dict(meta + data)
        self.n = 0

    def _new(self, body, data=b""):
        self.n += 1
        fid = f"id{self.n}"
        mime = body.get("mimeType", "application/octet-stream")
        self.s[fid] = dict(id=fid, name=body["name"], mimeType=mime, parents=body.get("parents", []),
                           size=str(len(data)), modifiedTime=f"2026-01-01T00:00:{self.n:02d}Z", data=data, trashed=False)
        return self._pub(fid)

    def _pub(self, fid):
        d = self.s[fid]
        return {k: v for k, v in d.items() if k not in ("data", "trashed")}

    def list(self, q, **kw):
        def run():
            res = []
            for d in self.s.values():
                if d["trashed"]:
                    continue
                ok = True
                m = re.search(r"'([^']+)' in parents", q)
                if m and m.group(1) not in d["parents"]:
                    ok = False
                m = re.search(r"name='((?:[^'\\]|\\.)*)'", q)
                if m and d["name"] != m.group(1).replace("\\'", "'"):
                    ok = False
                m = re.search(r"name contains '([^']*)'", q)
                if m and m.group(1).lower() not in d["name"].lower():
                    ok = False
                m = re.search(r"mimeType='([^']+)'", q)
                if m and d["mimeType"] != m.group(1):
                    ok = False
                if ok:
                    res.append(self._pub(d["id"]))
            return {"files": res}
        return FakeReq(run)

    def create(self, body, media_body=None, **kw):
        def run():
            data = media_body.getbytes(0, media_body.size()) if media_body else b""
            return self._new(body, data)
        return FakeReq(run)

    def update(self, fileId, body=None, media_body=None, **kw):
        def run():
            d = self.s[fileId]
            if body:
                if "name" in body:
                    d["name"] = body["name"]
                if body.get("trashed"):
                    d["trashed"] = True
            if media_body is not None:
                d["data"] = media_body.getbytes(0, media_body.size())
                d["size"] = str(len(d["data"]))
            return self._pub(fileId)
        return FakeReq(run)

    def get_media(self, fileId, **kw):
        return ("media", fileId)


class FakeDL:
    store = None

    def __init__(self, fh, req, chunksize=0):
        self.fh, self.fid = fh, req[1]

    def next_chunk(self, num_retries=0):
        self.fh.write(FakeDL.store[self.fid]["data"])

        class S:
            def progress(self_):
                return 1.0
        return S(), True


class FakeSvc:
    def __init__(self):
        self.store = {"root": dict(id="root", name="My Drive", mimeType=drive.FOLDER_MIME, parents=[], data=b"", trashed=False)}
        self._files = FakeFiles(self.store)

    def files(self):
        return self._files


def main():
    tmp = Path(tempfile.mkdtemp())
    config.CACHE_DIR = tmp / "cache"
    svc = FakeSvc()
    drive.MediaIoBaseDownload = FakeDL
    FakeDL.store = svc.store
    c = drive.DriveClient(service_factory=lambda: svc)

    # siapkan folder lokal
    src = tmp / "Karakter_Budi"
    (src / "textures").mkdir(parents=True)
    (src / "budi.glb").write_bytes(b"GLBDATA")
    (src / "budi.gltf").write_bytes(b"{}")
    (src / "textures" / "skin.png").write_bytes(b"PNG" * 10)
    (src / "kosong.txt").write_bytes(b"")

    root = c.upload_tree(src, "root")
    assert root.is_folder and root.name == "Karakter_Budi"
    kids = c.list_children(root.id)
    names = [k.name for k in kids]
    assert names == ["textures", "budi.glb", "budi.gltf", "kosong.txt"], names
    sub = c.list_children(kids[0].id)
    assert [s.name for s in sub] == ["skin.png"]

    # upload ulang file bernama sama -> update, bukan duplikat
    (src / "budi.glb").write_bytes(b"GLBDATA-V2")
    c.upload_file(src / "budi.glb", root.id)
    assert len([k for k in c.list_children(root.id) if k.name == "budi.glb"]) == 1
    assert svc.store[[k for k in c.list_children(root.id) if k.name == "budi.glb"][0].id]["data"] == b"GLBDATA-V2"

    # download rekursif
    out = tmp / "unduhan"
    base = c.download_tree(root, out)
    assert (base / "budi.glb").read_bytes() == b"GLBDATA-V2"
    assert (base / "textures" / "skin.png").exists()

    # preview: file utama + tekstur pendamping
    glb = next(k for k in c.list_children(root.id) if k.name == "budi.gltf")
    p = c.fetch_for_preview(glb)
    assert p.exists() and (p.parent / "textures" / "skin.png").exists()
    # cache: panggilan kedua tidak download ulang
    mt = p.stat().st_mtime_ns
    c.fetch_for_preview(glb)
    assert p.stat().st_mtime_ns == mt

    # pencarian, rename, trash
    assert [i.name for i in c.search("skin")] == ["skin.png"]
    c.rename(glb.id, "budi_baru.gltf")
    assert c.find_child("budi_baru.gltf", root.id)
    c.trash(glb.id)
    assert not c.find_child("budi_baru.gltf", root.id)
    # nama dengan tanda kutip
    q = c.ensure_folder("Aset 'Bagus'", "root")
    assert c.find_child("Aset 'Bagus'", "root").id == q.id
    assert c.ensure_path(["A", "B", "C"], "root")
    print("DRIVE MOCK OK")


if __name__ == "__main__":
    main()
