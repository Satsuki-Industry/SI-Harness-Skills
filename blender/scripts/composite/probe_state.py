# -*- coding: utf-8 -*-
"""探针：打印当前 blend 的关键状态（相机高度、桌面 z、尺度、单位）—— 别再猜。"""
import bpy
import json
from mathutils import Matrix

clip = bpy.data.movieclips[0]
obj = clip.tracking.objects.active
recon = obj.reconstruction
scene = bpy.context.scene
cam = scene.camera
f = sorted(int(c.frame) for c in recon.cameras)[0]
scene.frame_set(f)
bpy.context.view_layer.update()
C = cam.matrix_world.to_translation()
root = bpy.data.objects.get("__TRACK_ROOT__")
rscale = list(root.scale) if root else None
rloc = list(root.location) if root else None
props = {}
if root:
    for k in root.keys():
        try:
            props[k] = root[k] if not hasattr(root[k], "to_dict") else dict(root[k])
        except Exception:
            pass
tc = clip.tracking.camera
# 点云的最高/最低（判断桌面在哪一层）
zs = [t.bundle.z for t in obj.tracks if getattr(t, "has_bundle", False)]
print("[PROBE] " + json.dumps({
    "unit_settings_scale_length": scene.unit_settings.scale_length,
    "unit_system": scene.unit_settings.system,
    "cam_world": [round(float(v), 4) for v in C],
    "cam_z": round(float(C.z), 4),
    "root_scale": [round(float(v), 5) for v in rscale] if rscale else None,
    "root_loc": [round(float(v), 5) for v in rloc] if rloc else None,
    "root_props": {k: (v if isinstance(v, (int, float, str)) else str(v)) for k, v in props.items()},
    "cloud_z_min": round(min(zs), 4), "cloud_z_max": round(max(zs), 4),
    "cloud_z_median": round(sorted(zs)[len(zs) // 2], 4),
    "n_tracks": len(zs),
    "focal_px": round(float(tc.focal_length_pixels), 2),
    "clip_size": [int(clip.size[0]), int(clip.size[1])],
}, ensure_ascii=False), flush=True)
