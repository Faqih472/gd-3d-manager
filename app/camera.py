"""Kamera bergaya Blender: orbit, pan, zoom, dan terbang (WASD)."""
import math

import numpy as np


def perspective(fov_deg, aspect, near, far):
    f = 1.0 / math.tan(math.radians(fov_deg) / 2.0)
    m = np.zeros((4, 4), dtype=np.float64)
    m[0, 0] = f / aspect
    m[1, 1] = f
    m[2, 2] = (far + near) / (near - far)
    m[2, 3] = 2 * far * near / (near - far)
    m[3, 2] = -1.0
    return m


def look_at(eye, target, up=(0.0, 1.0, 0.0)):
    eye, target, up = (np.asarray(v, dtype=np.float64) for v in (eye, target, up))
    f = target - eye
    f /= np.linalg.norm(f)
    s = np.cross(f, up)
    s /= np.linalg.norm(s)
    u = np.cross(s, f)
    m = np.eye(4)
    m[0, :3], m[1, :3], m[2, :3] = s, u, -f
    m[0, 3], m[1, 3], m[2, 3] = -s @ eye, -u @ eye, f @ eye
    return m


class Camera:
    FOV = 50.0
    LIMIT = math.radians(89.0)

    def __init__(self):
        self.target = np.zeros(3)
        self.dist = 5.0
        self.yaw = math.radians(35)
        self.pitch = math.radians(-20)
        self.speed = 2.0          # satuan/detik saat terbang
        self.scene_extent = 5.0
        self._home = None

    # --- vektor dasar -----------------------------------------------------
    @property
    def forward(self):
        cp = math.cos(self.pitch)
        return np.array([math.sin(self.yaw) * cp, math.sin(self.pitch), -math.cos(self.yaw) * cp])

    @property
    def right(self):
        r = np.cross(self.forward, (0.0, 1.0, 0.0))
        return r / (np.linalg.norm(r) or 1.0)

    @property
    def up(self):
        return np.cross(self.right, self.forward)

    @property
    def eye(self):
        return self.target - self.forward * self.dist

    # --- matriks ----------------------------------------------------------
    def view(self):
        return look_at(self.eye, self.target)

    def projection(self, aspect):
        near = max(self.scene_extent * 0.001, 1e-4)
        far = max(self.scene_extent * 200.0, 100.0)
        return perspective(self.FOV, aspect, near, far)

    # --- kontrol ----------------------------------------------------------
    def frame(self, center, extent):
        """Arahkan kamera agar seluruh model terlihat."""
        self.scene_extent = max(float(extent), 1e-3)
        self.target = np.asarray(center, dtype=np.float64).copy()
        self.dist = self.scene_extent / (2 * math.tan(math.radians(self.FOV) / 2)) * 1.35 + self.scene_extent * 0.5
        self.speed = self.scene_extent * 0.6
        self._home = (self.target.copy(), self.dist, self.yaw, self.pitch)

    def reset(self):
        if self._home:
            self.target, self.dist, self.yaw, self.pitch = (
                self._home[0].copy(), self._home[1], self._home[2], self._home[3])

    def orbit(self, dx, dy):
        self.yaw += dx * 0.006
        self.pitch = float(np.clip(self.pitch - dy * 0.006, -self.LIMIT, self.LIMIT))

    def pan(self, dx, dy):
        k = self.dist * 0.0014
        self.target += (-self.right * dx + self.up * dy) * k

    def zoom(self, steps):
        self.dist = float(np.clip(self.dist * (0.88 ** steps), self.scene_extent * 0.005, self.scene_extent * 100))

    def look(self, dx, dy):
        """Mouse look ala FPS: kamera diam, arah berubah."""
        eye = self.eye.copy()
        self.yaw += dx * 0.004
        self.pitch = float(np.clip(self.pitch - dy * 0.004, -self.LIMIT, self.LIMIT))
        self.target = eye + self.forward * self.dist

    def fly(self, dt, keys, fast=False):
        """keys: set berisi 'w','a','s','d','up','down'."""
        move = np.zeros(3)
        if "w" in keys:
            move += self.forward
        if "s" in keys:
            move -= self.forward
        if "d" in keys:
            move += self.right
        if "a" in keys:
            move -= self.right
        if "up" in keys:
            move += (0.0, 1.0, 0.0)
        if "down" in keys:
            move -= (0.0, 1.0, 0.0)
        n = np.linalg.norm(move)
        if n > 0:
            self.target += move / n * self.speed * (3.0 if fast else 1.0) * dt
        return n > 0

    def change_speed(self, steps):
        self.speed = float(np.clip(self.speed * (1.2 ** steps), self.scene_extent * 0.02, self.scene_extent * 50))
