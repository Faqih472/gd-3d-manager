"""Dijalankan DI DALAM Blender (mode background) oleh Mahakarya3D.

  .blend : blender -b file.blend --python blender_to_glb.py -- out.glb
  lainnya: blender -b --factory-startup --python blender_to_glb.py -- in.fbx out.glb
"""
import sys

import bpy

args = sys.argv[sys.argv.index("--") + 1:]
if len(args) == 1:
    src, dst = None, args[0]
else:
    src, dst = args[0], args[1]

if src:
    ext = src.lower().rsplit(".", 1)[-1]
    if ext == "fbx":
        bpy.ops.import_scene.fbx(filepath=src)
    elif ext == "dae":
        bpy.ops.wm.collada_import(filepath=src)
    else:
        raise SystemExit("Format tidak didukung: " + ext)

bpy.ops.export_scene.gltf(filepath=dst, export_format="GLB", export_apply=True)
