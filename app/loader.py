"""Memuat model 3D (GLB/GLTF/OBJ/STL/PLY) menjadi array numpy siap render.

Format .blend/.fbx/.dae diubah dulu ke GLB memakai Blender (lihat convert_with_blender).
"""
import subprocess
import sys
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np
import trimesh
from PIL import Image

from . import config

SCRIPT_BLENDER = config.resource_dir() / "scripts" / "blender_to_glb.py"
SCRIPT_LIVE = config.resource_dir() / "scripts" / "blender_live.py"
MAX_TEX = 4096


@dataclass
class MeshPart:
    positions: np.ndarray            # (N,3) float32, sudah di world space
    normals: np.ndarray              # (N,3) float32
    uvs: np.ndarray                  # (N,2) float32 (konvensi OpenGL, v ke atas)
    colors: np.ndarray               # (N,4) float32 0..1
    indices: np.ndarray              # (M,) uint32
    texture: "Image.Image | None" = None
    base_color: tuple = (1.0, 1.0, 1.0, 1.0)
    alpha_cut: bool = False
    name: str = ""                  # nama material/mesh (untuk mencocokkan tekstur manual)
    has_uv: bool = False


@dataclass
class LoadedModel:
    name: str
    parts: list = field(default_factory=list)
    bounds_min: np.ndarray = None
    bounds_max: np.ndarray = None
    n_verts: int = 0
    n_tris: int = 0
    n_textures: int = 0

    @property
    def center(self):
        return (self.bounds_min + self.bounds_max) / 2.0

    @property
    def extent(self):
        return float(np.max(self.bounds_max - self.bounds_min)) or 1.0


def _prep_image(img):
    if img is None:
        return None
    try:
        img = img.convert("RGBA")
        if max(img.size) > MAX_TEX:
            s = MAX_TEX / max(img.size)
            img = img.resize((max(1, int(img.width * s)), max(1, int(img.height * s))), Image.LANCZOS)
        return img
    except Exception:
        return None


def _material_info(vis):
    """Ambil (image, base_color RGBA 0..1) dari material trimesh."""
    mat = getattr(vis, "material", None)
    if mat is None:
        return None, (1.0, 1.0, 1.0, 1.0)
    img = getattr(mat, "baseColorTexture", None)
    if img is None:
        img = getattr(mat, "image", None)
    color = getattr(mat, "baseColorFactor", None)
    if color is None:
        color = getattr(mat, "diffuse", None)
    if color is None:
        color = (255, 255, 255, 255)
    c = np.asarray(color, dtype=np.float32).ravel()
    if c.size == 3:
        c = np.append(c, 255.0)
    if c.max() > 1.0:
        c = c / 255.0
    return _prep_image(img), tuple(float(x) for x in c[:4])


def load_model(path) -> LoadedModel:
    path = Path(path)
    scene = trimesh.load(str(path), force="scene", process=False)
    model = LoadedModel(name=path.name)
    mins, maxs = [], []
    tex_count = 0

    for node in scene.graph.nodes_geometry:
        T, gname = scene.graph[node]
        g = scene.geometry.get(gname)
        if not isinstance(g, trimesh.Trimesh) or len(g.faces) == 0:
            continue
        A = np.asarray(T)[:3, :3]
        t = np.asarray(T)[:3, 3]
        pos = (np.asarray(g.vertices, dtype=np.float64) @ A.T + t).astype(np.float32)

        try:
            nrm = np.asarray(g.vertex_normals, dtype=np.float64)
        except Exception:
            nrm = np.tile([0.0, 1.0, 0.0], (len(pos), 1))
        try:
            nrm = nrm @ np.linalg.inv(A)
        except np.linalg.LinAlgError:
            pass
        ln = np.linalg.norm(nrm, axis=1, keepdims=True)
        ln[ln == 0] = 1
        nrm = (nrm / ln).astype(np.float32)

        faces = np.asarray(g.faces, dtype=np.uint32)
        if np.linalg.det(A) < 0:  # cermin -> balik urutan segitiga
            faces = faces[:, ::-1]

        vis = g.visual
        kind = getattr(vis, "kind", None)
        uv = np.zeros((len(pos), 2), dtype=np.float32)
        col = np.ones((len(pos), 4), dtype=np.float32)
        tex, base = None, (1.0, 1.0, 1.0, 1.0)

        has_uv = False
        if kind == "texture":
            tex, base = _material_info(vis)
            if vis.uv is not None and len(vis.uv) == len(pos):
                uv = np.asarray(vis.uv, dtype=np.float32)
                has_uv = True
            else:
                tex = None
        elif kind in ("vertex", "face"):
            try:
                vc = np.asarray(vis.vertex_colors, dtype=np.float32)
                if vc.shape[0] == len(pos):
                    col = vc / 255.0
            except Exception:
                pass
        else:
            base = (0.78, 0.78, 0.80, 1.0)
        if kind in ("vertex", "face") and np.allclose(col, col[0]) and np.allclose(col[0], [0.4, 0.4, 1.0, 1.0], atol=0.02):
            col[:] = (0.78, 0.78, 0.80, 1.0)  # warna default trimesh -> abu-abu netral

        alpha_cut = False
        if tex is not None:
            tex_count += 1
            alpha_cut = tex.getchannel("A").getextrema()[0] < 250

        mat = getattr(vis, "material", None)
        pname = str(getattr(mat, "name", "") or gname or "")
        model.parts.append(MeshPart(pos, nrm, uv, col.astype(np.float32), faces.ravel(), tex, base,
                                    alpha_cut, pname, has_uv))
        mins.append(pos.min(axis=0))
        maxs.append(pos.max(axis=0))
        model.n_verts += len(pos)
        model.n_tris += len(faces)

    if not model.parts:
        raise ValueError("Tidak ada mesh yang bisa ditampilkan di file ini.")
    model.bounds_min = np.min(mins, axis=0)
    model.bounds_max = np.max(maxs, axis=0)
    model.n_textures = tex_count
    return model


def find_blender():
    """Cari blender.exe di lokasi umum Windows / PATH."""
    import glob
    import shutil

    exe = shutil.which("blender")
    if exe:
        return exe
    patterns = [
        r"C:\Program Files\Blender Foundation\Blender*\blender.exe",
        r"C:\Program Files (x86)\Blender Foundation\Blender*\blender.exe",
        r"C:\Program Files (x86)\Steam\steamapps\common\Blender\blender.exe",
        r"C:\Program Files\WindowsApps\BlenderFoundation.Blender*\Blender\blender.exe",
        r"D:\Program Files\Blender Foundation\Blender*\blender.exe",
        r"D:\Blender*\blender.exe",
        r"C:\Blender*\blender.exe",
        r"C:\Program Files\Blender Foundation\Blender*\blender-launcher.exe",
        "/Applications/Blender.app/Contents/MacOS/Blender",
        "/usr/bin/blender",
    ]
    for p in patterns:
        hits = sorted(glob.glob(p), reverse=True)
        if hits:
            return hits[0]
    return ""


def convert_with_blender(blender_exe, src, dst):
    """Ubah .blend/.fbx/.dae -> .glb lewat Blender mode background."""
    if not blender_exe or not Path(blender_exe).exists():
        raise RuntimeError(
            "Pratinjau .blend/.fbx butuh Blender. Atur lokasi blender.exe di Pengaturan."
        )
    src, dst = str(src), str(dst)
    Path(dst).parent.mkdir(parents=True, exist_ok=True)
    if src.lower().endswith(".blend"):
        cmd = [blender_exe, "-b", src, "--python", str(SCRIPT_BLENDER), "--", dst]
    else:
        cmd = [blender_exe, "-b", "--factory-startup", "--python", str(SCRIPT_BLENDER), "--", src, dst]
    flags = 0x08000000 if sys.platform == "win32" else 0  # CREATE_NO_WINDOW
    r = subprocess.run(cmd, capture_output=True, text=True, timeout=600, creationflags=flags)
    if not Path(dst).exists():
        tail = (r.stderr or r.stdout or "")[-400:]
        raise RuntimeError("Konversi Blender gagal: " + tail)
    return dst


def apply_textures(model, paths):
    """Pasang tekstur manual dari file gambar ke bagian model yang belum bertekstur.

    - Gambar dicocokkan ke material lewat nama (mis. 'kayu.png' -> material 'kayu').
    - Jika tidak ada yang cocok dan hanya 1 gambar dipilih, gambar dipakai untuk
      semua bagian yang belum bertekstur.
    Mengembalikan (jumlah_bagian_terpasang, pesan).
    """
    imgs = []
    for p in paths:
        try:
            im = _prep_image(Image.open(p))
        except Exception:
            im = None
        if im is not None:
            imgs.append((Path(p).stem.lower(), im))
    if not imgs:
        return 0, "Gambar tidak bisa dibaca. Pakai PNG/JPG."

    targets = [p for p in model.parts if p.texture is None]
    if not targets:
        targets = list(model.parts)  # semua sudah bertekstur -> izinkan timpa
    no_uv = [p for p in targets if not p.has_uv]
    targets = [p for p in targets if p.has_uv]
    if not targets:
        return 0, "Model ini tidak punya UV map, jadi tekstur tidak bisa dipasang."

    def pick(part):
        n = part.name.lower()
        for stem, im in imgs:
            if stem and (stem in n or n in stem):
                return im
        return None

    done = 0
    for part in targets:
        im = pick(part)
        if im is None and len(imgs) == 1:
            im = imgs[0][1]
        if im is None:
            continue
        part.texture = im
        part.base_color = (1.0, 1.0, 1.0, 1.0)
        part.alpha_cut = im.getchannel("A").getextrema()[0] < 250
        done += 1

    model.n_textures = sum(1 for p in model.parts if p.texture is not None)
    if done == 0:
        return 0, "Nama gambar tidak cocok dengan nama material. Pilih 1 gambar saja untuk dipakai ke semua bagian."
    return done, f"Tekstur terpasang di {done} bagian."
