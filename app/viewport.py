"""Widget viewer 3D (QOpenGLWidget) dengan kontrol ala Blender + terbang WASD."""
import time

import moderngl
from PySide6.QtCore import QPointF, Qt, QTimer
from PySide6.QtGui import QCursor, QGuiApplication
from PySide6.QtOpenGLWidgets import QOpenGLWidget
from PySide6.QtWidgets import QApplication, QLabel, QLineEdit

from .camera import Camera
from .renderer import Renderer

KEYMAP = {
    Qt.Key_W: "w", Qt.Key_A: "a", Qt.Key_S: "s", Qt.Key_D: "d",
    Qt.Key_E: "up", Qt.Key_Space: "up", Qt.Key_Q: "down", Qt.Key_C: "down",
}

HINT = ("<b>Klik kiri</b> putar · <b>Shift+klik</b> geser · <b>Scroll</b> zoom · <b>F</b> fokus<br>"
        "<b>W A S D</b> terbang · <b>E / Q</b> naik-turun · <b>Klik kanan</b> tahan: lihat sekeliling · "
        "<b>Shift</b> ngebut")


class Viewport(QOpenGLWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setFocusPolicy(Qt.StrongFocus)
        self.cam = Camera()
        self.ctx = None
        self.renderer = None
        self._fbo = None
        self._fbo_id = None
        self._pending = None          # (model,) menunggu diunggah ke GPU
        self.model = None
        self.wire = False
        self.grid = True
        self.keys = set()
        self._drag = None
        self._last = QPointF()
        self._rmb = False
        self._saved_pos = None
        self._t = time.perf_counter()

        self.hud = QLabel(self)
        self.hud.setObjectName("hud")
        self.hud.setAttribute(Qt.WA_TransparentForMouseEvents)
        self.hint = QLabel(HINT, self)
        self.hint.setObjectName("hint")
        self.hint.setAttribute(Qt.WA_TransparentForMouseEvents)
        self.msg = QLabel("", self)
        self.msg.setObjectName("viewmsg")
        self.msg.setAlignment(Qt.AlignCenter)
        self.msg.setAttribute(Qt.WA_TransparentForMouseEvents)
        self.set_message("Pilih file 3D (.glb .gltf .obj .stl .ply .blend .fbx) untuk dipratinjau")

        self.timer = QTimer(self)
        self.timer.timeout.connect(self._tick)
        self.timer.start(16)

    # --- API ---------------------------------------------------------------
    def show_model(self, model):
        self._pending = (model,)
        self._keep_cam = False
        self.model = model
        self._update_hud()
        self.set_message("")
        self.update()

    def _update_hud(self):
        m = self.model
        if m is None:
            self.hud.setText("")
        else:
            txt = (f"<b>{m.name}</b><br>{m.n_verts:,} vertex · {m.n_tris:,} segitiga · "
                   f"{m.n_textures} tekstur")
            if any(part.has_uv and part.texture is None for part in m.parts):
                txt += "<br><span style='color:#ffb454'>Tekstur belum termuat → klik tombol <b>Load Texture</b></span>"
            self.hud.setText(txt)
        self.hud.adjustSize()

    def refresh_model(self):
        """Upload ulang model ke GPU (setelah tekstur dipasang manual) tanpa reset kamera."""
        if self.model is None:
            return
        self._keep_cam = True
        self._pending = (self.model,)
        self._update_hud()
        self.update()

    def set_message(self, text):
        self.msg.setText(text)
        self.msg.setVisible(bool(text))
        self._layout_overlays()

    def set_wireframe(self, on):
        self.wire = on
        self.update()

    def set_grid(self, on):
        self.grid = on
        self.update()

    def frame_model(self):
        if self.model is not None:
            self.cam.frame(self.model.center, self.model.extent)
            self.update()

    def reset_camera(self):
        self.cam.reset()
        self.update()

    # --- OpenGL ------------------------------------------------------------
    def initializeGL(self):
        self.ctx = moderngl.create_context()
        self.renderer = Renderer(self.ctx)

    def paintGL(self):
        if self.renderer is None:
            return
        if self._pending is not None:
            (model,) = self._pending
            self._pending = None
            self.renderer.set_model(model)
            if model is not None and not getattr(self, "_keep_cam", False):
                self.cam.yaw, self.cam.pitch = 0.62, -0.35
                self.cam.frame(model.center, model.extent)
            self._keep_cam = False
        glo = self.defaultFramebufferObject()
        if self._fbo is None or self._fbo_id != glo:
            if self._fbo is not None:
                self._fbo.release()
            self._fbo = self.ctx.detect_framebuffer(glo)
            self._fbo_id = glo
        dpr = self.devicePixelRatioF()
        w, h = max(1, int(self.width() * dpr)), max(1, int(self.height() * dpr))
        self._fbo.viewport = (0, 0, w, h)
        self.renderer.render(
            self._fbo, self.cam.view(), self.cam.projection(w / h), self.cam.eye,
            wireframe=self.wire, show_grid=self.grid)

    def resizeEvent(self, e):
        super().resizeEvent(e)
        self._layout_overlays()

    def _layout_overlays(self):
        self.hud.move(12, 10)
        self.hud.adjustSize()
        self.hint.adjustSize()
        self.hint.move(max(8, (self.width() - self.hint.width()) // 2), self.height() - self.hint.height() - 10)
        self.msg.resize(self.width(), 40)
        self.msg.move(0, self.height() // 2 - 20)

    # --- animasi -----------------------------------------------------------
    def _tick(self):
        now = time.perf_counter()
        dt = min(now - self._t, 0.1)
        self._t = now
        if self.keys and self.model is not None:
            fast = bool(QGuiApplication.keyboardModifiers() & Qt.ShiftModifier)
            if self.cam.fly(dt, self.keys, fast):
                self.update()

    # --- input -------------------------------------------------------------
    def enterEvent(self, e):
        if not isinstance(QApplication.focusWidget(), QLineEdit):
            self.setFocus()
        super().enterEvent(e)

    def focusOutEvent(self, e):
        self.keys.clear()
        super().focusOutEvent(e)

    def keyPressEvent(self, e):
        if e.isAutoRepeat():
            return
        if e.key() in KEYMAP:
            self.keys.add(KEYMAP[e.key()])
        elif e.key() in (Qt.Key_F, Qt.Key_Home):
            self.frame_model()
        else:
            super().keyPressEvent(e)

    def keyReleaseEvent(self, e):
        if not e.isAutoRepeat() and e.key() in KEYMAP:
            self.keys.discard(KEYMAP[e.key()])
        super().keyReleaseEvent(e)

    def _center_global(self):
        return QPointF(self.mapToGlobal(self.rect().center()))

    def mousePressEvent(self, e):
        self.setFocus()
        self._last = e.position()
        if e.button() == Qt.RightButton:
            self._rmb = True
            self._saved_pos = QCursor.pos()
            self.setCursor(Qt.BlankCursor)
            QCursor.setPos(self._center_global().toPoint())
        elif e.button() in (Qt.LeftButton, Qt.MiddleButton):
            self._drag = e.button()

    def mouseMoveEvent(self, e):
        if self._rmb:
            c = self._center_global()
            d = e.globalPosition() - c
            if abs(d.x()) + abs(d.y()) < 1:
                return
            self.cam.look(d.x(), d.y())
            QCursor.setPos(c.toPoint())
            self.update()
            return
        if self._drag is None:
            return
        p = e.position()
        d = p - self._last
        self._last = p
        if (e.modifiers() & Qt.ShiftModifier) or self._drag == Qt.MiddleButton:
            self.cam.pan(d.x(), d.y())
        else:
            self.cam.orbit(d.x(), d.y())
        self.update()

    def mouseReleaseEvent(self, e):
        if e.button() == Qt.RightButton and self._rmb:
            self._rmb = False
            self.unsetCursor()
            if self._saved_pos is not None:
                QCursor.setPos(self._saved_pos)
        elif e.button() == self._drag:
            self._drag = None

    def wheelEvent(self, e):
        steps = e.angleDelta().y() / 120.0
        if self._rmb:
            self.cam.change_speed(steps)
        else:
            self.cam.zoom(steps)
        self.update()
        e.accept()

    def closeEvent(self, e):
        self.timer.stop()
        super().closeEvent(e)
