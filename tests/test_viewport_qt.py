"""Tes Viewport asli (QOpenGLWidget + moderngl) di dalam Qt, termasuk kontrol kamera & terbang WASD.

Jalankan (Linux tanpa layar):  xvfb-run -a python tests/test_viewport_qt.py
Di Windows cukup:               python tests/test_viewport_qt.py
"""
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

import numpy as np  # noqa: E402
from PySide6.QtCore import Qt  # noqa: E402
from PySide6.QtGui import QSurfaceFormat  # noqa: E402
from PySide6.QtTest import QTest  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402

from app.loader import load_model  # noqa: E402
from app.theme import apply_theme  # noqa: E402
from app.viewport import Viewport  # noqa: E402


def _ensure_model():
    p = ROOT / "tests" / "test_model.glb"
    if not p.exists():
        sys.path.insert(0, str(ROOT / "tests"))
        import render_test
        render_test.make_test_glb(p)


def main():
    fmt = QSurfaceFormat()
    fmt.setVersion(3, 3)
    fmt.setProfile(QSurfaceFormat.CoreProfile)
    fmt.setDepthBufferSize(24)
    fmt.setSamples(4)
    QSurfaceFormat.setDefaultFormat(fmt)
    app = QApplication([])
    apply_theme(app)

    vp = Viewport()
    vp.resize(900, 560)
    vp.show()
    for _ in range(10):
        app.processEvents()
        time.sleep(0.05)
    assert vp.renderer is not None, "konteks OpenGL tidak terbentuk"

    _ensure_model()
    m = load_model(ROOT / "tests" / "test_model.glb")
    vp.show_model(m)
    for _ in range(10):
        app.processEvents()
        time.sleep(0.03)
    vp.grab().save(str(ROOT / "tests" / "viewport_qt.png"))

    # kontrol kamera
    yaw0 = vp.cam.yaw
    d0 = vp.cam.dist
    vp.cam.orbit(100, 0)
    vp.cam.zoom(2)
    assert vp.cam.yaw != yaw0 and vp.cam.dist < d0

    # terbang: tahan W selama ~0.5 detik -> posisi kamera harus maju
    eye0 = vp.cam.eye.copy()
    fwd = vp.cam.forward.copy()
    vp.setFocus()
    QTest.keyPress(vp, Qt.Key_W)
    t = time.time()
    while time.time() - t < 0.5:
        app.processEvents()
        time.sleep(0.01)
    QTest.keyRelease(vp, Qt.Key_W)
    moved = vp.cam.eye - eye0
    print("maju:", np.round(moved, 3), "searah forward:", float(np.dot(moved, fwd)) > 0)
    assert np.dot(moved, fwd) > 0
    vp.grab().save(str(ROOT / "tests" / "viewport_qt_fly.png"))
    print("VIEWPORT QT OK")


if __name__ == "__main__":
    main()
