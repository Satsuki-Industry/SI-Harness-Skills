# -*- coding: utf-8 -*-
"""Blender 设置审计：**枚举式全量比对**"用户基线 vs 产物"。

为什么必须枚举，不能手挑键
--------------------------
第一版手挑了一份键表（engine / fps / 分辨率 / 视变换 / 单位 / samples / device），
结果**一上手就漏**：用户随即点出 `cycles.use_preview_denoising`（预览降噪默认开）
与 `cycles.volume_bounces`（体积光程 8）都不在表里 —— 而且"还有没有其他差别"**根本不该靠人肉查**。
⇒ 改成**遍历相关数据块的全部标量/枚举属性**，再按差异报告。
**判据从"我记得的键"变成"磁盘上的全部键"。**

为什么默认不加 `--factory-startup`
----------------------------------
`--factory-startup` 会**忽略用户的 `userpref.blend` 与 `startup.blend`**。两个后果：
① 产物里一堆参数不是用户的设置，用户得逐个改；② 双方环境不同 ⇒ **无法复现、无法纠错**。
用户偏好（Cycles 计算设备等）**不进 `.blend`**，只能靠"不剥偏好"来保证。

用法（⚠️ 故意不写 --factory-startup）：
  blender --background --python audit_blender_settings.py -- \
      [--blend <要审计的.blend>] [--out report.json] [--apply] [--keep "<键,逗号分隔>"] \
      [--exclude "<键,逗号分隔>"]

退出码：0 = 一致 / 仅刻意保留；2 = 有非刻意差异（可当交付门用）。
"""
import bpy
import sys
import os
import json

# 走查哪些数据块。**只走与"产物长什么样"有关的**；编辑行为（tool_settings）不进产物设置。
CONTAINERS = [
    ("", lambda s: s),
    ("render", lambda s: s.render),
    ("render.image_settings", lambda s: s.render.image_settings),
    ("render.ffmpeg", lambda s: getattr(s.render, "ffmpeg", None)),
    ("display_settings", lambda s: s.display_settings),
    ("view_settings", lambda s: s.view_settings),
    ("sequencer_colorspace_settings", lambda s: s.sequencer_colorspace_settings),
    ("unit_settings", lambda s: s.unit_settings),
    ("cycles", lambda s: getattr(s, "cycles", None)),
    ("eevee", lambda s: getattr(s, "eevee", None)),
    ("world", lambda s: getattr(s, "world", None)),
]

# 不进"必须一致"的键（**报告里仍会列出**，只是不判 FAIL）：
#   · filepath 这类**按项目而定**的路径。
EXCLUDE_DEFAULT = {
    "render.filepath",
    "render.bake.filepath",
}

# 🔴 **不是设置、绝不能抄**的键 —— 枚举式审计必然会撞上它们，必须显式隔离并**照原样报告**：
#   · 会话/UID/派生帧号：每次会话都不同，抄过去毫无意义；
#   · **插件存在场景上的 UI 状态**（Node Wrangler 的 `NW*`、即梦上传插件的 `jimeng_*`）：
#     那是**别的文件里的界面状态**，抄进产物是错的；
#   · `objects`：集合经 simplify 后的产物，不是标量设置。
IGNORE_KEYS = {
    "session_uid", "world.session_uid",
    "frame_float", "frame_current_final",
    "objects",
}
IGNORE_PREFIXES = ("NW", "jimeng_")


def is_non_setting(key):
    if key in IGNORE_KEYS:
        return "会话状态 / 集合派生项"
    for p in IGNORE_PREFIXES:
        if key.split(".")[-1].startswith(p):
            return f"插件 UI 状态（前缀 {p}*），属别的文件的界面状态"
    return None


def parse_args():
    argv = sys.argv
    argv = argv[argv.index("--") + 1:] if "--" in argv else []
    a = {"blend": None, "out": None, "quiet": False, "apply": False,
         "keep": "", "exclude": ""}
    i = 0
    while i < len(argv):
        if argv[i] == "--blend":
            a["blend"] = argv[i + 1]; i += 2
        elif argv[i] == "--out":
            a["out"] = argv[i + 1]; i += 2
        elif argv[i] == "--quiet":
            a["quiet"] = True; i += 1
        elif argv[i] == "--apply":
            a["apply"] = True; i += 1
        elif argv[i] == "--keep":
            a["keep"] = argv[i + 1]; i += 2
        elif argv[i] == "--exclude":
            a["exclude"] = argv[i + 1]; i += 2
        else:
            i += 1
    return a


def same(x, y, tol=1e-5):
    """浮点按容差比：显示精度差异（0.050876 vs 0.05088）不是真差异。"""
    if isinstance(x, bool) or isinstance(y, bool):
        return x == y
    if isinstance(x, (int, float)) and isinstance(y, (int, float)):
        return abs(float(x) - float(y)) <= tol * max(1.0, abs(float(x)), abs(float(y)))
    if isinstance(x, (list, tuple)) and isinstance(y, (list, tuple)) and len(x) == len(y):
        return all(same(a, b, tol) for a, b in zip(x, y))
    return x == y


def simplify(v):
    """能进 JSON 的就留下，指针/集合一律 None（跳过）。"""
    if isinstance(v, bool) or isinstance(v, int) or isinstance(v, str):
        return v
    if isinstance(v, float):
        return round(v, 8)
    try:
        if hasattr(v, "__len__") and not isinstance(v, str):
            items = list(v)
            if all(isinstance(x, (int, float)) for x in items) and len(items) <= 8:
                return [round(float(x), 8) for x in items]
    except Exception:  # noqa: BLE001
        pass
    return None


def walk(obj, prefix, out, counter):
    """枚举一个数据块的全部标量/枚举属性。"""
    if obj is None:
        return
    try:
        props = obj.bl_rna.properties
    except Exception:  # noqa: BLE001
        return
    for p in props:
        ident = p.identifier
        if ident in ("rna_type", "name", "bl_rna", "name_full"):
            continue
        try:
            raw = getattr(obj, ident)
        except Exception:  # noqa: BLE001
            counter["read_failed"] += 1
            continue
        val = simplify(raw)
        if val is None:
            counter["skipped_non_scalar"] += 1
            continue
        out[f"{prefix}.{ident}" if prefix else ident] = val
        counter["keys"] += 1


def snap_scene(scene):
    out, counter = {}, {"keys": 0, "read_failed": 0, "skipped_non_scalar": 0}
    for prefix, getter in CONTAINERS:
        try:
            walk(getter(scene), prefix, out, counter)
        except Exception:  # noqa: BLE001
            counter[f"container_failed:{prefix}"] = 1
    out["_counter"] = counter
    return out


def snap_prefs():
    """环境级：存在 userpref.blend 里的设置（**进不了 .blend**，靠不剥偏好保证）。"""
    p = bpy.context.preferences
    out = {}
    try:
        import addon_utils
        names = sorted({m.__name__ for m in addon_utils.modules()
                        if addon_utils.check(m.__name__)[1]})
        out["addons_enabled_count"] = len(names)
        out["addons_enabled"] = names
    except Exception as e:  # noqa: BLE001
        out["addons_error"] = repr(e)
    try:
        import addon_utils
        addon_utils.enable("cycles", default_set=False, persistent=False)
        cp = p.addons["cycles"].preferences
        out["cycles.compute_device_type"] = getattr(cp, "compute_device_type", None)
        out["cycles.devices_in_use"] = [d.name for d in getattr(cp, "devices", [])
                                        if bool(d.use)]
    except Exception as e:  # noqa: BLE001
        out["cycles.error"] = repr(e)
    out["OCIO_env"] = os.environ.get("OCIO")
    out["script_directories"] = [d.name for d in getattr(p.filepaths, "script_directories", [])]
    return out


def set_path(scene, path, value):
    parts = path.split(".")
    obj = scene
    for p in parts[:-1]:
        obj = getattr(obj, p)
    setattr(obj, parts[-1], value)


def main():
    a = parse_args()
    info = {
        "blender_version": bpy.app.version_string,
        "factory_startup_active": bool(bpy.app.factory_startup),
        "user_config_dir": bpy.utils.user_resource("CONFIG"),
    }
    keep = {k.strip() for k in a["keep"].split(",") if k.strip()}
    excl = set(EXCLUDE_DEFAULT) | {k.strip() for k in a["exclude"].split(",") if k.strip()}

    env = {"preferences": snap_prefs(), "startup_scene": snap_scene(bpy.context.scene)}
    base = env["startup_scene"]

    diff, applied, failed, extra = {}, {}, {}, None
    if a["blend"]:
        path = os.path.abspath(a["blend"])
        bpy.ops.wm.open_mainfile(filepath=path)
        cur = snap_scene(bpy.context.scene)
        env["target"] = {"path": path, "file_scene": cur}

        if a["apply"]:
            for k, want in base.items():
                if k.startswith("_") or k in keep or k in excl:
                    continue
                if is_non_setting(k):
                    continue
                if same(cur.get(k), want):
                    continue
                try:
                    set_path(bpy.context.scene, k, want)
                    applied[k] = want
                except Exception as e:  # noqa: BLE001
                    failed[k] = f"{type(e).__name__}: {e}"
            bpy.ops.wm.save_as_mainfile(filepath=path)
            cur = snap_scene(bpy.context.scene)
            env["target"]["file_scene"] = cur

        for k, v in base.items():
            if k.startswith("_"):
                continue
            fv = cur.get(k, "<missing>")
            if same(fv, v):
                continue
            reason = is_non_setting(k)
            quant = None
            if k in applied:
                # 写了但回读还不等 ⇒ 该属性**本身量化/夹取**（实测：
                # `white_balance_temperature = 6500.0` 回读 `6499.75390625`）。这不算差异。
                try:
                    d = (abs(float(fv) - float(v)) if isinstance(fv, (int, float))
                         else None)
                except Exception:  # noqa: BLE001
                    d = None
                quant = {"requested": applied[k], "readback": fv, "abs_delta": d}
            diff[k] = {"user_baseline": v, "file": fv,
                       "kept_deliberately": k in keep,
                       "excluded": k in excl,
                       "non_setting": reason,
                       "quantized_after_apply": quant}
        extra = {k: v for k, v in cur.items()
                 if not k.startswith("_") and k not in base}

    hard = {k: v for k, v in diff.items()
            if not v["kept_deliberately"] and not v["excluded"]
            and not v["non_setting"] and not v["quantized_after_apply"]}
    ignored = {k: v for k, v in diff.items() if v["non_setting"]}
    quantized = {k: v for k, v in diff.items() if v["quantized_after_apply"]}
    soft = {k: v for k, v in diff.items()
            if v["kept_deliberately"] or v["excluded"]}
    rep = {
        "info": info, "env": env,
        "counts": base.get("_counter", {}),
        "applied": applied, "apply_failed": failed,
        "kept_deliberately": sorted(keep), "excluded": sorted(excl),
        "diff_all": diff, "diff_hard": hard,
        "ignored_non_settings": ignored,
        "quantized_after_apply": quantized,
        "extra_keys_in_file": extra,
        "verdict": ("NO_TARGET" if not a["blend"]
                    else ("MATCH" if not diff
                          else ("DIFF" if hard else "MATCH_EXCEPT_DELIBERATE"))),
    }
    print("[SETTINGS] " + json.dumps(rep, ensure_ascii=False, indent=2), flush=True)
    if a["out"]:
        with open(a["out"], "w", encoding="utf-8") as fh:
            json.dump(rep, fh, ensure_ascii=False, indent=2)
    if hard:
        sys.exit(2)


main()
