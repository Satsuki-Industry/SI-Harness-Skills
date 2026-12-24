"""Task-owned scene boxes and explicit, uniform-scale asset placement.

Run with Blender --background [input.blend] --python-exit-code 1 --python
<this script> -- blockout|place --plan <json> --reference-dir <reference artifacts>
--output <new.blend> [--instance <id> ...]. No camera solve, import or generation.
The plan is layout/provenance evidence, never a second stage/state authority.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
from pathlib import Path
import re
import sys


def sha256(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def vector(value, *, positive=False):
    if (not isinstance(value, list) or len(value) != 3
            or any(isinstance(x, bool) or not isinstance(x, (float, int))
                   or not math.isfinite(x) or (positive and x <= 0) for x in value)):
        raise ValueError("three finite coordinates required; dimensions must be positive")
    return value


def file_evidence(item, base):
    path = (base / item["path"]).resolve()
    if not path.is_file() or sha256(path) != item["sha256"]:
        raise ValueError("missing or changed evidence: " + str(path))
    return path


def validate_plan(plan, base, mode="blockout", selected=()):
    if mode not in {"blockout", "place"}:
        raise ValueError("unknown assembly operation")
    if plan.get("schema") != "scene-assembly-plan-v1":
        raise ValueError("unsupported scene assembly plan")
    concept = plan["concept"]
    if (concept.get("selection") not in {"specified", "chosen"}
            or concept.get("confirmed_by") != "user" or not concept.get("confirmation_evidence")):
        raise ValueError("user-specified or user-chosen concept and decision reference required")
    file_evidence(concept, base)
    frame = plan["coordinate_frame"]
    if frame.get("up_axis") != "Z" or frame.get("unit") != "meter" or not frame.get("scale_basis"):
        raise ValueError("Z-up meter layout and explicit scale evidence/assumption required")
    if plan.get("deliverable") not in {"shot", "environment", "asset", "animated_asset"}:
        raise ValueError("explicit deliverable scope required")
    assets, instances, proxies = {}, {}, set()
    for asset in plan["assets"]:
        ident = asset["object_id"]
        if not re.fullmatch(r"[a-z0-9_]+", ident) or ident in assets:
            raise ValueError("safe unique object_id required")
        if asset.get("classification") not in {"blender", "tripo", "skip"} or not asset.get("reason"):
            raise ValueError("explicit per-object route and reason required")
        if asset.get("completeness") not in {"full", "truncated_inferrable", "truncated_unknown"}:
            raise ValueError("known completeness classification required")
        assets[ident] = asset
    for instance in plan["instances"]:
        ident, obj = instance["instance_id"], instance["object_id"]
        if not re.fullmatch(r"[a-z0-9_]+", ident) or ident in instances:
            raise ValueError("safe unique instance_id required")
        if obj not in assets or assets[obj]["classification"] == "skip":
            raise ValueError("instance must reference an active asset prototype")
        proxy = instance["proxy_name"]
        if not isinstance(proxy, str) or not proxy or proxy in proxies:
            raise ValueError("unique explicit proxy names required")
        proxies.add(proxy)
        for field in ("position", "rotation_degrees", "dimensions"):
            vector(instance[field], positive=field == "dimensions")
        instances[ident] = instance
    if not instances:
        raise ValueError("at least one layout instance required")
    if mode == "place":
        if not selected or len(set(selected)) != len(selected) or any(i not in instances for i in selected):
            raise ValueError("explicit unique placement instance IDs required")
        roots = set()
        for ident in selected:
            instance = instances[ident]
            asset = assets[instance["object_id"]]
            if asset["completeness"] == "truncated_unknown":
                raise ValueError("unknown hidden structure must be resolved before placement")
            if asset["completeness"] == "truncated_inferrable" and not asset.get("inference_basis"):
                raise ValueError("completion inference basis required")
            placement = instance["placement"]
            names = placement["roots"]
            if (not isinstance(names, list) or not names or any(not isinstance(n, str) or not n for n in names)
                    or len(set(names)) != len(names) or roots.intersection(names)):
                raise ValueError("each instance needs its own explicit asset roots")
            roots.update(names)
            for field in ("source_anchor", "source_rotation_degrees"):
                vector(placement[field])
            scale = placement["uniform_scale"]
            if isinstance(scale, bool) or not isinstance(scale, (int, float)) or not math.isfinite(scale) or scale <= 0:
                raise ValueError("positive uniform scale required; anisotropic fitting is not supported")
            if not placement.get("axis_note") or not placement.get("scale_note"):
                raise ValueError("source-axis and scale explanations required")
            file_evidence(placement["provenance"], base)
    return assets, instances


def layout_signature(plan, instance):
    payload = {key: instance[key] for key in
               ("instance_id", "object_id", "proxy_name", "position", "rotation_degrees", "dimensions")}
    payload["concept_sha256"] = plan["concept"]["sha256"]
    payload["coordinate_frame"] = plan["coordinate_frame"]
    return hashlib.sha256(json.dumps(payload, sort_keys=True).encode("utf-8")).hexdigest()


def scene_unit_scale():
    import bpy
    scale = bpy.context.scene.unit_settings.scale_length
    if not math.isfinite(scale) or scale <= 0:
        raise ValueError("scene unit scale must be positive and finite")
    return scale


def layout_matrix(instance, meters_per_unit=1.0):
    from mathutils import Euler, Matrix
    return (Matrix.Translation([x / meters_per_unit for x in instance["position"]])
            @ Euler([math.radians(x) for x in instance["rotation_degrees"]], "XYZ").to_matrix().to_4x4())


def build_blockout(plan):
    import bpy
    if any(bpy.data.objects.get(i["proxy_name"]) for i in plan["instances"]):
        raise ValueError("proxy name already exists; never replace an existing object")
    name = "SR_Blockout"
    if bpy.data.collections.get(name):
        raise ValueError("task blockout collection already exists")
    meters_per_unit = scene_unit_scale()
    collection = bpy.data.collections.new(name)
    bpy.context.scene.collection.children.link(collection)
    created = []
    for instance in plan["instances"]:
        w, d, h = [x / meters_per_unit for x in instance["dimensions"]]
        vertices = [(x*w/2, y*d/2, z*h) for z in (0, 1) for y in (-1, 1) for x in (-1, 1)]
        faces = [(0, 2, 3, 1), (4, 5, 7, 6), (0, 1, 5, 4), (2, 6, 7, 3), (0, 4, 6, 2), (1, 3, 7, 5)]
        mesh = bpy.data.meshes.new(instance["proxy_name"] + "_mesh")
        mesh.from_pydata(vertices, [], faces)
        mesh.update()
        proxy = bpy.data.objects.new(instance["proxy_name"], mesh)
        collection.objects.link(proxy)
        proxy.matrix_world = layout_matrix(instance, meters_per_unit)
        proxy["sr_meters_per_unit"] = meters_per_unit
        proxy["sr_instance_id"] = instance["instance_id"]
        proxy["sr_object_id"] = instance["object_id"]
        proxy["sr_layout_signature"] = layout_signature(plan, instance)
        created.append(proxy.name)
    bpy.context.view_layer.update()
    return {"created_proxies": created, "scene_meters_per_unit": meters_per_unit,
            "camera_changed": False, "production_ready": False}


def place_assets(plan, selected):
    import bpy
    from mathutils import Euler, Matrix, Vector
    instances = {i["instance_id"]: i for i in plan["instances"]}
    prepared, used = [], set()
    meters_per_unit = scene_unit_scale()
    # Validate every selected hierarchy before changing even the first one.
    for ident in selected:
        instance = instances[ident]
        proxy = bpy.data.objects.get(instance["proxy_name"])
        if (proxy is None or proxy.name not in bpy.context.scene.objects or proxy.get("sr_instance_id") != ident
                or proxy.get("sr_layout_signature") != layout_signature(plan, instance)):
            raise ValueError("unregistered or stale proxy: " + ident)
        if proxy.modifiers or proxy.constraints or proxy.parent or proxy.animation_data:
            raise ValueError("proxy has external, animated or modified spatial dependencies")
        if abs(proxy.get("sr_meters_per_unit", 0) - meters_per_unit) > 1e-9:
            raise ValueError("scene unit scale changed after blockout; reconcile layout first")
        expected = layout_matrix(instance, meters_per_unit)
        if max(abs(proxy.matrix_world[r][c] - expected[r][c]) for r in range(4) for c in range(4)) > 1e-5:
            raise ValueError("proxy transform changed; reconcile accepted layout first")
        if proxy.type != "MESH":
            raise ValueError("registered proxy must remain a box mesh")
        w, d, h = [x / meters_per_unit for x in instance["dimensions"]]
        expected_bounds = [(-w/2, -d/2, 0), (w/2, d/2, h)]
        actual = [[fn(v.co[a] for v in proxy.data.vertices) for a in range(3)] for fn in (min, max)]
        if any(abs(actual[b][a]-expected_bounds[b][a]) > 1e-5 for b in range(2) for a in range(3)):
            raise ValueError("proxy geometry changed; reconcile layout first")
        anchor_name = "SR_Placed_" + ident
        if bpy.data.objects.get(anchor_name):
            raise ValueError("instance already placed; create a new reviewed version")
        placement = instance["placement"]
        roots = [bpy.data.objects.get(n) for n in placement["roots"]]
        if any(root is None or root.parent is not None for root in roots):
            raise ValueError("asset roots must exist and have no external parent")
        hierarchy = {obj for root in roots for obj in (root, *root.children_recursive)}
        if (used.intersection(hierarchy) or proxy in hierarchy
                or not any(obj.type == "MESH" for obj in hierarchy)
                or any(obj.name not in bpy.context.scene.objects for obj in hierarchy)
                or any(not math.isfinite(v) for obj in hierarchy for row in obj.matrix_world for v in row)
                or any(obj.type not in {"MESH", "EMPTY", "CURVE", "ARMATURE"} for obj in hierarchy)
                or any(obj.library or obj.constraints or obj.animation_data or obj.modifiers for obj in hierarchy)
                or any(obj.get("sr_instance_id") is not None for obj in hierarchy)):
            raise ValueError("shared, protected, linked, constrained or animated hierarchy is not a staging asset")
        used.update(hierarchy)
        correction = Euler([math.radians(x) for x in placement["source_rotation_degrees"]], "XYZ").to_matrix().to_4x4()
        transform = (expected @ correction @ Matrix.Scale(placement["uniform_scale"], 4)
                     @ Matrix.Translation(-Vector(placement["source_anchor"])))
        prepared.append((instance, proxy, roots, hierarchy, transform, anchor_name))
    results = []
    for instance, proxy, roots, hierarchy, transform, anchor_name in prepared:
        anchor = bpy.data.objects.new(anchor_name, None)
        bpy.context.scene.collection.objects.link(anchor)
        anchor.matrix_world = transform
        anchor["sr_instance_id"] = instance["instance_id"]
        anchor["sr_object_id"] = instance["object_id"]
        for root in roots:
            original = root.matrix_world.copy()
            root.parent = anchor
            root.matrix_parent_inverse = Matrix.Identity(4)
            root.matrix_world = transform @ original
        proxy.hide_render = True
        proxy.hide_set(True)
        bpy.context.view_layer.update()
        bounds = [tuple(obj.matrix_world @ Vector(corner)) for obj in hierarchy if obj.type == "MESH" for corner in obj.bound_box]
        results.append({"instance_id": instance["instance_id"], "object_id": instance["object_id"],
                        "proxy": proxy.name, "anchor": anchor.name, "roots": [r.name for r in roots],
                        "world_bounds": [[fn(v[a] for v in bounds) for a in range(3)] for fn in (min, max)] if bounds else [],
                        "uniform_scale": instance["placement"]["uniform_scale"], "visual_review": "required"})
    return {"placed": results, "scene_meters_per_unit": meters_per_unit,
            "camera_changed": False, "production_ready": False}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=("blockout", "place"))
    parser.add_argument("--plan", required=True)
    parser.add_argument("--reference-dir", required=True)
    parser.add_argument("--output", required=True)
    parser.add_argument("--instance", action="append", default=[])
    parser.add_argument("--check-only", action="store_true")
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else sys.argv[1:]
    args = parser.parse_args(argv)
    plan_path = Path(args.plan).resolve()
    before = sha256(plan_path)
    plan = json.loads(plan_path.read_text(encoding="utf-8"))
    validate_plan(plan, plan_path.parent, args.mode, args.instance)
    # Existing evidence gates remain authoritative; this tool never writes them.
    from validate_reference_artifacts import validate
    reference_dir = Path(args.reference_dir).resolve()
    observation = json.loads((reference_dir / "reference_observation.json").read_text(encoding="utf-8"))
    from scene_baseline import primary_source
    primary = primary_source(observation)['path']
    if Path(primary).resolve() != file_evidence(plan["concept"], plan_path.parent):
        raise ValueError("reference evidence is not for the selected primary concept")
    gate = validate(reference_dir, "blockout_entry" if args.mode == "blockout" else "blockout")
    if gate["status"] == "FAIL":
        raise ValueError("reference evidence gate not passed: " + json.dumps(gate))
    output = Path(args.output).resolve()
    receipt = output.with_suffix(".assembly.json")
    if output.suffix.lower() != ".blend" or output.exists() or receipt.exists():
        raise ValueError("new .blend and receipt paths required")
    if args.check_only:
        print(json.dumps({"status": "CHECKED", "production_ready": False}))
        return
    import bpy
    if bpy.data.filepath and Path(bpy.data.filepath).resolve() == output:
        raise ValueError("must not overwrite input working scene")
    if sha256(plan_path) != before:
        raise ValueError("plan changed during preflight")
    result = build_blockout(plan) if args.mode == "blockout" else place_assets(plan, args.instance)
    output.parent.mkdir(parents=True, exist_ok=True)
    bpy.ops.wm.save_as_mainfile(filepath=str(output))
    result.update(schema="scene-assembly-receipt-v1", plan_sha256=before, output=str(output),
                  output_sha256=sha256(output), mode=args.mode, concept_sha256=plan["concept"]["sha256"])
    with receipt.open("x", encoding="utf-8") as stream:
        json.dump(result, stream, indent=2)
        stream.write("\n")
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    main()
