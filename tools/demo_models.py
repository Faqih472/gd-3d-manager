"""Membuat model 3D contoh (prosedural) untuk gambar/GIF dokumentasi."""
from pathlib import Path

import numpy as np
import trimesh
from PIL import Image, ImageDraw, ImageFilter
from trimesh.visual import ColorVisuals, TextureVisuals
from trimesh.visual.material import PBRMaterial


def wood_image(size=512, seed=3):
    rng = np.random.default_rng(seed)
    y = np.linspace(0, 1, size)[:, None]
    x = np.linspace(0, 1, size)[None, :]
    grain = np.sin((y * 38 + np.sin(x * 6 + rng.random() * 6) * 1.6) * np.pi) * 0.5 + 0.5
    noise = rng.random((size, size)) * 0.15
    v = np.clip(0.55 + 0.35 * grain + noise, 0, 1)
    img = np.stack([140 * v + 40, 88 * v + 22, 48 * v + 10], -1).clip(0, 255).astype(np.uint8)
    im = Image.fromarray(img, "RGB")
    d = ImageDraw.Draw(im)
    for i in range(0, size, size // 4):          # papan kayu
        d.line([(0, i), (size, i)], fill=(60, 34, 16), width=5)
    d.rectangle((0, 0, size - 1, size - 1), outline=(60, 34, 16), width=10)
    return im.filter(ImageFilter.GaussianBlur(0.6))


def _box(extents, center, image=None, name="kayu", color=None, uv=True):
    b = trimesh.creation.box(extents=extents)
    b.apply_translation(center)
    b.unmerge_vertices()
    if color is not None:
        b.visual = ColorVisuals(b, vertex_colors=np.tile(np.array(color, dtype=np.uint8), (len(b.vertices), 1)))
        return b
    v, n = b.vertices, b.face_normals
    lo = b.bounds[0]
    uvs = np.zeros((len(v), 2))
    for fi, f in enumerate(b.faces):
        ax = int(np.argmax(np.abs(n[fi])))
        keep = [a for a in range(3) if a != ax]
        for vi in f:
            uvs[vi] = ((v[vi][keep[0]] - lo[keep[0]]) / extents[keep[0]], (v[vi][keep[1]] - lo[keep[1]]) / extents[keep[1]])
    mat = PBRMaterial(name=name, baseColorTexture=image) if image is not None else PBRMaterial(name=name)
    b.visual = TextureVisuals(uv=uvs, material=mat)
    return b


def _col(mesh, rgb):
    mesh.visual = ColorVisuals(mesh, vertex_colors=np.tile(np.array(list(rgb) + [255], dtype=np.uint8), (len(mesh.vertices), 1)))
    return mesh


def robot():
    s = trimesh.Scene()
    body = _col(trimesh.creation.box((1.2, 1.5, 0.8)), (70, 130, 220)); body.apply_translation((0, 1.4, 0))
    chest = _col(trimesh.creation.box((0.7, 0.5, 0.05)), (255, 170, 60)); chest.apply_translation((0, 1.5, 0.43))
    head = _col(trimesh.creation.box((0.9, 0.7, 0.7)), (210, 215, 225)); head.apply_translation((0, 2.55, 0))
    visor = _col(trimesh.creation.box((0.72, 0.22, 0.05)), (40, 220, 255)); visor.apply_translation((0, 2.6, 0.37))
    ant = _col(trimesh.creation.cylinder(0.04, 0.5), (200, 200, 210)); ant.apply_translation((0, 3.15, 0))
    tip = _col(trimesh.creation.icosphere(2, 0.12), (255, 80, 80)); tip.apply_translation((0, 3.45, 0))
    for sx in (-1, 1):
        arm = _col(trimesh.creation.cylinder(0.14, 1.3), (180, 185, 200)); arm.apply_translation((sx * 0.85, 1.4, 0))
        hand = _col(trimesh.creation.icosphere(2, 0.22), (255, 170, 60)); hand.apply_translation((sx * 0.85, 0.7, 0))
        leg = _col(trimesh.creation.box((0.4, 0.9, 0.5)), (60, 70, 95)); leg.apply_translation((sx * 0.35, 0.45, 0))
        foot = _col(trimesh.creation.box((0.5, 0.15, 0.8)), (40, 45, 60)); foot.apply_translation((sx * 0.35, 0.08, 0.1))
        for m in (arm, hand, leg, foot):
            s.add_geometry(m)
    for m in (body, chest, head, visor, ant, tip):
        s.add_geometry(m)
    return s


def table(img):
    s = trimesh.Scene()
    s.add_geometry(_box((3.0, 0.18, 1.6), (0, 1.3, 0), img))
    for x in (-1.3, 1.3):
        for z in (-0.65, 0.65):
            s.add_geometry(_box((0.2, 1.2, 0.2), (x, 0.6, z), img))
    return s


def crate(img=None):
    return trimesh.Scene([_box((1.6, 1.6, 1.6), (0, 0.8, 0), img)])


def tree():
    s = trimesh.Scene()
    trunk = _col(trimesh.creation.cylinder(0.22, 1.0, sections=10), (110, 70, 40)); trunk.apply_translation((0, 0.5, 0))
    s.add_geometry(trunk)
    for i, (r, h, y) in enumerate([(1.3, 1.3, 1.5), (1.0, 1.2, 2.3), (0.7, 1.1, 3.0)]):
        c = _col(trimesh.creation.cone(r, h, sections=9), (40 + i * 25, 150 - i * 12, 70)); c.apply_translation((0, y, 0))
        s.add_geometry(c)
    return s


def crystal():
    s = trimesh.Scene()
    rng = np.random.default_rng(7)
    for i, (x, z, h, r) in enumerate([(0, 0, 2.4, 0.55), (0.7, 0.2, 1.5, 0.35), (-0.65, 0.25, 1.7, 0.4), (0.2, -0.7, 1.2, 0.3)]):
        c = trimesh.creation.cone(r, h, sections=6)
        c2 = trimesh.creation.cone(r, h * 0.35, sections=6); c2.apply_transform(trimesh.transformations.rotation_matrix(np.pi, (1, 0, 0)))
        c2.apply_translation((0, 0, 0))
        m = trimesh.util.concatenate([c, c2]); m.apply_translation((x, z, h * 0.35 + 0.1))
        m.apply_transform(trimesh.transformations.rotation_matrix(-np.pi / 2, (1, 0, 0)))
        _col(m, (120 + i * 25, 90 + 30 * (i % 2), 255))
        s.add_geometry(m)
    return s


def build_all(out: Path):
    out.mkdir(parents=True, exist_ok=True)
    img = wood_image()
    img.save(out / "kayu.png")
    robot().export(out / "robot_scifi.glb")
    table(img).export(out / "meja_kayu.glb")
    crate(None).export(out / "peti_kayu.glb")      # punya UV, TANPA tekstur -> untuk demo Load Texture
    tree().export(out / "pohon_lowpoly.glb")
    crystal().export(out / "kristal_ajaib.glb")
    return out


if __name__ == "__main__":
    print(build_all(Path("/tmp/demo")))
