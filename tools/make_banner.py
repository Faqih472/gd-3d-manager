"""Membuat docs/media/banner.png dari ikon + screenshot hero (jalankan setelah make_docs_media.py)."""
import subprocess
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter, ImageFont

ROOT = Path(__file__).resolve().parent.parent
M = ROOT / "docs" / "media"


def font(size, bold=True):
    f = subprocess.run(["fc-match", "-f", "%{file}", "Noto Sans:bold" if bold else "Noto Sans"],
                       capture_output=True, text=True).stdout
    return ImageFont.truetype(f, size)


W, H = 1280, 360
bg = Image.new("RGB", (W, H))
px = bg.load()
for y in range(H):
    for x in range(W):
        t = (x / W) * 0.6 + (y / H) * 0.4
        px[x, y] = (int(17 + 14 * t), int(19 + 12 * t), int(33 + 28 * (1 - t)))
glow = Image.new("RGB", (W, H), (0, 0, 0))
ImageDraw.Draw(glow).ellipse((820, -60, 1300, 420), fill=(70, 60, 150))
bg = Image.blend(bg, Image.composite(glow, bg, glow.convert("L").point(lambda v: 255 if v else 0)).filter(ImageFilter.GaussianBlur(90)), 0.45)

# robot dari screenshot asli, dipotong bersih dari latar (latar viewer sangat gelap)
import numpy as np  # noqa: E402

hero = Image.open(M / "hero.png").convert("RGB")
rob = hero.crop((930, 190, 1230, 620)).resize((260, 373), Image.LANCZOS)
lum = np.array(rob).max(axis=2).astype(float)
alpha = Image.fromarray((np.clip((lum - 52) / 26, 0, 1) * 255).astype(np.uint8))
alpha = alpha.filter(ImageFilter.MaxFilter(5)).filter(ImageFilter.MinFilter(3)).filter(ImageFilter.GaussianBlur(1.1))
bg.paste(rob, (940, -6), alpha)

d = ImageDraw.Draw(bg)
icon = Image.open(ROOT / "assets" / "icon.png").convert("RGBA").resize((120, 120), Image.LANCZOS)
bg.paste(icon, (64, 70), icon)
d.text((208, 72), "Mahakarya3D", font=font(74), fill=(244, 246, 252))
d.text((212, 160), "Gudang aset 3D di Google Drive kamu", font=font(30, False), fill=(190, 198, 222))
x = 64
for label, col in [("Pratinjau 3D langsung", (255, 154, 46)), ("Integrasi Blender", (110, 130, 255)), ("Sinkron realtime", (71, 209, 154)), ("Load Texture", (184, 140, 255))]:
    f = font(22)
    w = d.textlength(label, font=f) + 36
    d.rounded_rectangle((x, 250, x + w, 296), 23, fill=(27, 31, 51), outline=col, width=2)
    d.text((x + 18, 273), label, font=f, fill=(236, 239, 248), anchor="lm")
    x += w + 14
bg.save(M / "banner.png", optimize=True)
print("banner ok")
