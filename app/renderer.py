"""Renderer OpenGL (moderngl): model bertekstur, grid, latar gradasi, wireframe."""
import math

import moderngl
import numpy as np

from .loader import LoadedModel

MESH_VS = """
#version 330
uniform mat4 mvp;
in vec3 in_pos; in vec3 in_nrm; in vec2 in_uv; in vec4 in_col;
out vec3 v_pos; out vec3 v_nrm; out vec2 v_uv; out vec4 v_col;
void main() {
    v_pos = in_pos; v_nrm = in_nrm; v_uv = in_uv; v_col = in_col;
    gl_Position = mvp * vec4(in_pos, 1.0);
}
"""

MESH_FS = """
#version 330
uniform vec3 cam_pos;
uniform sampler2D tex;
uniform int use_tex;
uniform int alpha_cut;
uniform int flat_color;
uniform vec4 base;
in vec3 v_pos; in vec3 v_nrm; in vec2 v_uv; in vec4 v_col;
out vec4 frag;
void main() {
    if (flat_color == 1) { frag = vec4(0.75, 0.80, 0.95, 1.0); return; }
    vec3 N = normalize(v_nrm);
    vec3 V = normalize(cam_pos - v_pos);
    if (!gl_FrontFacing) N = -N;
    vec4 albedo = base * v_col;
    if (use_tex == 1) {
        vec4 t = texture(tex, v_uv);
        t.rgb = pow(t.rgb, vec3(2.2));
        albedo *= t;
        if (alpha_cut == 1 && t.a < 0.5) discard;
    }
    vec3 L1 = normalize(vec3(0.5, 0.9, 0.6));
    vec3 L2 = normalize(vec3(-0.6, 0.3, -0.5));
    float diff = max(dot(N, L1), 0.0) * 0.85 + max(dot(N, L2), 0.0) * 0.35 + max(dot(N, V), 0.0) * 0.30;
    vec3 hemi = mix(vec3(0.10, 0.10, 0.13), vec3(0.36, 0.38, 0.44), N.y * 0.5 + 0.5);
    vec3 H = normalize(L1 + V);
    float spec = pow(max(dot(N, H), 0.0), 40.0) * 0.18;
    vec3 col = albedo.rgb * (hemi + diff) + vec3(spec);
    col = col / (1.0 + 0.12 * col);
    frag = vec4(pow(col, vec3(1.0 / 2.2)), 1.0);
}
"""

LINE_VS = """
#version 330
uniform mat4 mvp;
uniform vec3 cam_pos;
uniform float fade;
in vec3 in_pos; in vec4 in_col;
out vec4 v_col;
void main() {
    float d = distance(in_pos, cam_pos);
    float a = clamp(1.0 - d / fade, 0.0, 1.0);
    v_col = vec4(in_col.rgb, in_col.a * a);
    gl_Position = mvp * vec4(in_pos, 1.0);
}
"""

LINE_FS = """
#version 330
in vec4 v_col;
out vec4 frag;
void main() { frag = v_col; }
"""

BG_VS = """
#version 330
in vec2 in_pos;
out float v_t;
void main() { v_t = in_pos.y * 0.5 + 0.5; gl_Position = vec4(in_pos, 0.999, 1.0); }
"""

BG_FS = """
#version 330
in float v_t;
out vec4 frag;
void main() { frag = vec4(mix(vec3(0.045, 0.050, 0.070), vec3(0.135, 0.150, 0.215), v_t), 1.0); }
"""


def _nice_step(extent):
    raw = extent / 8.0
    p = 10 ** math.floor(math.log10(max(raw, 1e-9)))
    for m in (1, 2, 5, 10):
        if raw <= m * p:
            return m * p
    return 10 * p


class _GpuPart:
    def __init__(self, ctx, prog, part):
        data = np.hstack([part.positions, part.normals, part.uvs, part.colors]).astype("f4")
        self.vbo = ctx.buffer(data.tobytes())
        self.ibo = ctx.buffer(part.indices.astype("u4").tobytes())
        self.vao = ctx.vertex_array(
            prog, [(self.vbo, "3f 3f 2f 4f", "in_pos", "in_nrm", "in_uv", "in_col")], self.ibo)
        self.n = len(part.indices)
        self.base = part.base_color
        self.alpha_cut = part.alpha_cut
        self.texture = None
        if part.texture is not None:
            img = part.texture.transpose(1)  # FLIP_TOP_BOTTOM: baris pertama GL = bawah gambar
            self.texture = ctx.texture(img.size, 4, img.tobytes())
            self.texture.build_mipmaps()
            self.texture.filter = (moderngl.LINEAR_MIPMAP_LINEAR, moderngl.LINEAR)
            try:
                self.texture.anisotropy = 8.0
            except Exception:
                pass
            self.texture.repeat_x = self.texture.repeat_y = True

    def release(self):
        for o in (self.vao, self.vbo, self.ibo, self.texture):
            if o is not None:
                o.release()


class Renderer:
    def __init__(self, ctx: moderngl.Context):
        self.ctx = ctx
        self.mesh_prog = ctx.program(vertex_shader=MESH_VS, fragment_shader=MESH_FS)
        self.line_prog = ctx.program(vertex_shader=LINE_VS, fragment_shader=LINE_FS)
        self.bg_prog = ctx.program(vertex_shader=BG_VS, fragment_shader=BG_FS)
        quad = np.array([-1, -1, 1, -1, -1, 1, 1, 1], dtype="f4")
        self._bg_vbo = ctx.buffer(quad.tobytes())
        self._bg_vao = ctx.vertex_array(self.bg_prog, [(self._bg_vbo, "2f", "in_pos")])
        self.parts = []
        self.grid_vao = None
        self.grid_vbo = None
        self.grid_n = 0
        self.grid_fade = 10.0

    # --- data model -------------------------------------------------------
    def set_model(self, model: "LoadedModel | None"):
        for p in self.parts:
            p.release()
        self.parts = []
        if self.grid_vao is not None:
            self.grid_vao.release()
            self.grid_vbo.release()
            self.grid_vao = self.grid_vbo = None
        if model is None:
            return
        for part in model.parts:
            self.parts.append(_GpuPart(self.ctx, self.mesh_prog, part))
        self._build_grid(model)

    def _build_grid(self, model):
        ext = model.extent
        step = _nice_step(ext)
        half = int(max(10, math.ceil(ext * 2.5 / step)))
        floor_y = float(model.bounds_min[1])
        cx, cz = float(model.center[0]), float(model.center[2])
        cx, cz = round(cx / step) * step, round(cz / step) * step
        rows = []
        minor, major = (0.5, 0.55, 0.65, 0.20), (0.7, 0.75, 0.9, 0.35)
        for i in range(-half, half + 1):
            c = major if i % 5 == 0 else minor
            x, z = cx + i * step, cz + i * step
            if i != 0:
                rows.append([x, floor_y, cz - half * step, *c, x, floor_y, cz + half * step, *c])
                rows.append([cx - half * step, floor_y, z, *c, cx + half * step, floor_y, z, *c])
        red, blue = (0.95, 0.30, 0.30, 0.85), (0.35, 0.55, 1.0, 0.85)
        rows.append([cx - half * step, floor_y, cz, *red, cx + half * step, floor_y, cz, *red])
        rows.append([cx, floor_y, cz - half * step, *blue, cx, floor_y, cz + half * step, *blue])
        data = np.array(rows, dtype="f4").reshape(-1, 7)
        self.grid_vbo = self.ctx.buffer(data.tobytes())
        self.grid_vao = self.ctx.vertex_array(self.line_prog, [(self.grid_vbo, "3f 4f", "in_pos", "in_col")])
        self.grid_n = len(data)
        self.grid_fade = half * step * 1.1

    # --- gambar -----------------------------------------------------------
    def render(self, fbo, view, proj, cam_pos, wireframe=False, show_grid=True):
        ctx = self.ctx
        fbo.use()
        ctx.wireframe = False
        ctx.disable(moderngl.DEPTH_TEST | moderngl.BLEND | moderngl.CULL_FACE)
        fbo.clear(0.05, 0.055, 0.075, 1.0)
        self._bg_vao.render(moderngl.TRIANGLE_STRIP)

        ctx.enable(moderngl.DEPTH_TEST)
        mvp = (proj @ view).T.astype("f4").tobytes()
        cam = tuple(float(x) for x in cam_pos)

        if show_grid and self.grid_vao is not None:
            ctx.enable(moderngl.BLEND)
            ctx.blend_func = moderngl.SRC_ALPHA, moderngl.ONE_MINUS_SRC_ALPHA
            self.line_prog["mvp"].write(mvp)
            self.line_prog["cam_pos"].value = cam
            self.line_prog["fade"].value = float(self.grid_fade)
            self.grid_vao.render(moderngl.LINES, vertices=self.grid_n)
            ctx.disable(moderngl.BLEND)

        prog = self.mesh_prog
        prog["mvp"].write(mvp)
        prog["cam_pos"].value = cam
        prog["flat_color"].value = 0
        ctx.wireframe = wireframe
        for p in self.parts:
            prog["base"].value = p.base
            prog["alpha_cut"].value = 1 if p.alpha_cut else 0
            if p.texture is not None:
                p.texture.use(0)
                prog["tex"].value = 0
                prog["use_tex"].value = 1
            else:
                prog["use_tex"].value = 0
            p.vao.render(moderngl.TRIANGLES, vertices=p.n)
        ctx.wireframe = False
