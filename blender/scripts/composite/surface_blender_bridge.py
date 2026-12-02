"""Read camera/observations or audit a packaged surface. Run inside Blender.

--mode export --out cameras.json
--mode audit --surface fit.json --out audit.json [--stamp]
"""
import argparse
import os
import sys
import bpy
from mathutils import Matrix, Vector
from bpy_extras.object_utils import world_to_camera_view

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from tracking_contract import write_json, sha256


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--mode", choices=("export", "audit"), required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--surface")
    ap.add_argument("--stamp", action="store_true")
    a = ap.parse_args(sys.argv[sys.argv.index("--")+1:])
    clips = [c for c in bpy.data.movieclips if c.tracking.objects.active.reconstruction.is_valid]
    if len(clips) != 1:
        raise RuntimeError("select a blend with exactly one valid tracked clip")
    clip = clips[0]
    obj = clip.tracking.objects.active
    tc = clip.tracking.camera
    W, H = map(int, clip.size)
    data = {"schema": "surface-camera-v1", "blend": bpy.data.filepath,
            "clip_path": bpy.path.abspath(clip.filepath), "clip_name": clip.name,
            "size": [W,H], "fps": clip.fps, "frame_start": clip.frame_start,
            "frame_count": clip.frame_duration,
            "camera": {"f_px": float(tc.focal_length_pixels),
                       "principal_bottom_left_px": list(tc.principal_point_pixels),
                       "pixel_aspect": float(tc.pixel_aspect), "model": tc.distortion_model,
                       "k": [float(tc.k1),float(tc.k2),float(tc.k3)]},
            "frames": {str(c.frame): {"cam2recon": [list(row) for row in c.matrix],
                                     "error_px": float(c.average_error)}
                       for c in obj.reconstruction.cameras}, "tracks": []}
    for t in obj.tracks:
        if not t.has_bundle:
            continue
        data["tracks"].append({"name": t.name, "point": list(t.bundle),
                               "observations": {str(m.frame): [float(m.co.x*W),float((1-m.co.y)*H)]
                                                for m in t.markers if not m.mute}})
    if a.mode == "export":
        write_json(a.out, data)
        return
    import json
    surface = json.load(open(a.surface, encoding="utf-8"))
    root = bpy.data.objects.get("__TRACK_ROOT__")
    cam = bpy.context.scene.camera
    if root is None or cam is None:
        raise RuntimeError("surface root or camera missing")
    if a.stamp:
        cam.data.sensor_fit="HORIZONTAL"
        cam.data.sensor_width=tc.sensor_width
        cam.data.lens=tc.focal_length
        cx,cy_bottom=tc.principal_point_pixels
        cam.data.shift_x=(W/2-cx)/W
        cam.data.shift_y=(H/2-cy_bottom)/W
    first = min(map(int, data["frames"]))
    bpy.context.scene.frame_set(first)
    bpy.context.view_layer.update()
    M = Matrix(data["frames"][str(first)]["cam2recon"])
    T = cam.matrix_world @ M.inverted()
    A, B = [T @ Vector(p) for p in surface["far_corners_recon"]]
    n = (T.to_3x3() @ Vector(surface["n_recon"])).normalized()
    width = (B-A).length
    heights = []
    worst = 0.0
    projection_worst=0.0
    for f,row in data["frames"].items():
        bpy.context.scene.frame_set(int(f));bpy.context.view_layer.update()
        actual = cam.matrix_world
        expected = T @ Matrix(row["cam2recon"])
        worst = max(worst,max(abs(actual[i][j]-expected[i][j]) for i in range(4) for j in range(4)))
        heights.append(actual.translation.z)
        for recon_point in surface["far_corners_recon"]:
            local=Matrix(row["cam2recon"]).inverted()@Vector(recon_point)
            if local.z>=-1e-6:raise RuntimeError("surface corner behind camera")
            cx,cy=tc.principal_point_pixels
            expected_xy=(-tc.focal_length_pixels*local.x/local.z+cx,
                          tc.focal_length_pixels*local.y/local.z+H-cy)
            uv=world_to_camera_view(bpy.context.scene,cam,T@Vector(recon_point))
            got_xy=(uv.x*W,(1-uv.y)*H)
            projection_worst=max(projection_worst,max(abs(got_xy[i]-expected_xy[i]) for i in (0,1)))
    scale_info = surface.get("calibration")
    expected_width = scale_info["length_m"] if scale_info else surface["width_recon"]
    checks = {"camera_follows_solve": worst < 1e-5,
              "plane_is_z_up": n.z > 1-1e-6,
              "corners_at_z0": max(abs(A.z),abs(B.z)) < 1e-5,
              "cameras_above_surface": min(heights)>0,
              "reference_length_matches": abs(width-expected_width) < 1e-5*max(1,expected_width)}
    checks["render_camera_matches_rectified_intrinsics"]=projection_worst<.01
    if a.stamp:
        root["__surface__"] = {"schema": "surface-geometry-v1", "fit_sha256": sha256(a.surface),
                               "pack_id": surface["pack_id"],
                               "scale_source": scale_info["source"] if scale_info else "unscaled",
                               "validated_surface_frames": surface["validated_frames"]}
        bpy.ops.wm.save_as_mainfile(filepath=bpy.data.filepath)
    write_json(a.out,{"schema":"surface-package-audit-v1", "checks":checks,
                      "passed":all(checks.values()), "width":width, "min_camera_height":min(heights),
                      "max_pose_diff":worst, "surface_geometry_only":True,
                      "render_projection_worst_px":projection_worst,
                      "scale_source":scale_info, "blend":bpy.data.filepath})
    if not all(checks.values()):
        raise RuntimeError("packaged surface audit failed")


if __name__ == "__main__":
    main()
