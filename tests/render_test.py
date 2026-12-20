"""Tes render offscreen (tanpa jendela): buat GLB bertekstur -> load -> render -> PNG.

Jalankan:  python tests/render_test.py   (hasil: tests/out_*.png)
"""
import sys
from pathlib import Path

import moderngl
import numpy as np
import trimesh
from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from app.camera import Camera  # noqa: E402
from app.loader import load_model  # noqa: E402
from app.renderer import Renderer  # noqa: E402

OUT = Path(__file__).parent


def make_test_glb(path):
    # tekstur asimetris: atas merah, bawah biru, kotak putih kiri-atas
    img = Image.new("RGB", (256, 256), (30, 80, 220))
    d = ImageDraw.Draw(img)
    d.rectangle([0, 0, 255, 127], fill=(220, 40, 40))
    d.rectangle([10, 10, 70, 70], fill=(255, 255, 255))
    plane = trimesh.Trimesh(
        vertices=[[-1, -1, 0], [1, -1, 0], [1, 1, 0], [-1, 1, 0]],
        faces=[[0, 1, 2], [0, 2, 3]],
        process=False,
    )
    uv = np.array([[0, 0], [1, 0], [1, 1], [0, 1]], dtype=float)  # konvensi GL (v ke atas)
    plane.visual = trimesh.visual.TextureVisuals(uv=uv, material=trimesh.visual.material.PBRMaterial(baseColorTexture=img))
    sphere = trimesh.creation.icosphere(subdivisions=3, radius=0.6)
    sphere.apply_translation([2.2, 0, 0])
    sphere.visual.vertex_colors = np.tile([240, 160, 40, 255], (len(sphere.vertices), 1))
    scene = trimesh.Scene()
    scene.add_geometry(plane, node_name="plane")
    scene.add_geometry(sphere, node_name="ball")
    scene.export(str(path))


def render(model, cam, size, out, wire=False):
    ctx = moderngl.create_standalone_context(backend="egl")
    r = Renderer(ctx)
    r.set_model(model)
    color = ctx.texture(size, 4)
    depth = ctx.depth_renderbuffer(size)
    fbo = ctx.framebuffer(color, depth)
    r.render(fbo, cam.view(), cam.projection(size[0] / size[1]), cam.eye, wireframe=wire)
    img = Image.frombytes("RGBA", size, fbo.read(components=4)).transpose(Image.FLIP_TOP_BOTTOM)
    img.save(out)
    return img


if __name__ == "__main__":
    glb = OUT / "test_model.glb"
    make_test_glb(glb)
    m = load_model(glb)
    print("verts", m.n_verts, "tris", m.n_tris, "tex", m.n_textures, "bounds", m.bounds_min, m.bounds_max)
    cam = Camera()
    cam.frame(m.center, m.extent)
    cam.yaw, cam.pitch = 0.0, 0.0
    img = render(m, cam, (640, 400), OUT / "out_front.png")
    # cek orientasi tekstur: piksel atas-kiri bidang harus merah, bawah biru
    px = img.load()
    w, h = img.size
    print("sample top (expect red-ish):", px[int(w * 0.40), int(h * 0.38)])
    print("sample bottom (expect blue-ish):", px[int(w * 0.40), int(h * 0.62)])
    cam.yaw, cam.pitch = np.radians(35), np.radians(-20)
    render(m, cam, (640, 400), OUT / "out_orbit.png")
    render(m, cam, (640, 400), OUT / "out_wire.png", wire=True)
    print("OK")
