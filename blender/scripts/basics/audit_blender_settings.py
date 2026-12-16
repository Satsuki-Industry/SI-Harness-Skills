# -*- coding: utf-8 -*-
"""枚举比较用户启动设置和目标工程。仅在独立后台进程运行，不使用 --factory-startup。

  blender --background --python-exit-code 2 --python audit_blender_settings.py --
       [--blend <源工程.blend>] [--out <新报告.json>] [--keep <键列表>] [--exclude <键列表>]
       [--apply --output-blend <新工程.blend>]

默认只读。修正须经授权；仅在内存检查及临时副本重开检查均通过后发布新文件。
退出码 0 表示无硬差异或仅采集基线；2 表示参数错误、操作失败或存在硬差异。
"""
import argparse
import bpy
import sys
import os
import json
import math
from pathlib import Path
from uuid import uuid4

# 仅审计与交付物相关的数据块，不检查 tool_settings 等编辑状态。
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

# 项目专属路径仅列入报告，不作为硬差异。
EXCLUDE_DEFAULT = {
    "render.filepath",
    "render.bake.filepath",
}

# 会话标识、派生帧号、集合及插件界面状态不得写入候选。
IGNORE_KEYS = {
    "session_uid", "world.session_uid",
    "frame_float", "frame_current_final",
    "objects",
}
IGNORE_PREFIXES = ("NW", "jimeng_")
TEMPERATURE = 'view_settings.white_balance_temperature'


def is_non_setting(key):
    if key in IGNORE_KEYS:
        return "会话状态 / 集合派生项"
    for p in IGNORE_PREFIXES:
        if key.split(".")[-1].startswith(p):
            return f"插件 UI 状态（前缀 {p}*），属别的文件的界面状态"
    return None


def parse_args():
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    # 在载入工程前固定相对路径的基准。
    parser.add_argument('--blend', type=lambda p: Path(p).absolute())
    parser.add_argument('--out', type=lambda p: Path(p).absolute())
    parser.add_argument('--output-blend', type=lambda p: Path(p).absolute())
    parser.add_argument('--apply', action='store_true')
    parser.add_argument('--quiet', action='store_true')
    parser.add_argument('--keep', default='')
    parser.add_argument('--exclude', default='')
    args = parser.parse_args(sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else [])
    if args.apply != bool(args.output_blend) or (args.apply and not args.blend):
        parser.error('--apply requires --blend and --output-blend; do not specify an output blend in read-only mode')
    if args.blend and (not bpy.app.background or bpy.data.is_dirty or bpy.data.filepath):
        parser.error('start a clean background process with the user startup scene; pass the project via --blend only')
    if args.blend and not args.blend.is_file():
        parser.error('source file is missing')
    if args.output_blend and args.output_blend.suffix.lower() != '.blend':
        parser.error('--output-blend must be a new .blend file')
    if args.out and args.out.suffix.lower() != '.json':
        parser.error('--out must be a new .json report')
    for path in (args.output_blend, args.out):
        if path and (not path.parent.is_dir() or os.path.lexists(path) or ':' in path.name):
            parser.error(f'expected a new file inside an existing directory: {path}')
    return args


def same(x, y, tol=1e-5):
    """浮点按容差比：显示精度差异（0.050876 vs 0.05088）不是真差异。"""
    if isinstance(x, bool) or isinstance(y, bool):
        return x is y
    if isinstance(x, int) and isinstance(y, int):
        return x == y
    if isinstance(x, (int, float)) and isinstance(y, (int, float)):
        return (math.isfinite(x) and math.isfinite(y)
                and abs(x - y) <= tol * max(1.0, abs(x), abs(y)))
    if isinstance(x, (list, tuple)) and isinstance(y, (list, tuple)) and len(x) == len(y):
        return all(same(a, b, tol) for a, b in zip(x, y))
    return x == y


def matches(key, x, y):
    # 白平衡使用绝对温差，不能让其他浮点属性的相对容差放宽上限。
    return same(x, y, tol=0.0 if key == TEMPERATURE else 1e-5)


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


def quantization(key, want, actual):
    # 仅此键已有 6500 K → 6499.75390625 K 的回读记录。不得扩大为任意属性豁免。
    if key != TEMPERATURE:
        return None
    if not all(type(x) in (int, float) and math.isfinite(x) for x in (want, actual)):
        return None
    delta = abs(want - actual)
    if delta <= 0.25:
        return {'requested': want, 'readback': actual, 'abs_delta': delta}
    return None


def compare(rep, cur):
    base = rep['env']['startup_scene']
    diff = {}
    for key, want in base.items():
        if key.startswith('_'):
            continue
        actual = cur.get(key, '<missing>')
        if key not in rep['apply_failed'] and key in cur and matches(key, actual, want):
            continue
        diff[key] = {
            'user_baseline': want, 'file': actual,
            'kept_deliberately': key in rep['kept_deliberately'],
            'excluded': key in rep['excluded'], 'non_setting': is_non_setting(key),
            'quantized_after_apply': quantization(key, want, actual) if key in rep['applied'] else None,
        }
    hard = {k: v for k, v in diff.items()
            if not v['kept_deliberately'] and not v['excluded']
            and not v['non_setting'] and not v['quantized_after_apply']}
    rep.update(diff_all=diff, diff_hard=hard,
               ignored_non_settings={k: v for k, v in diff.items() if v['non_setting']},
               quantized_after_apply={k: v for k, v in diff.items() if v['quantized_after_apply']},
               extra_keys_in_file={k: v for k, v in cur.items() if not k.startswith('_') and k not in base},
               verdict='DIFF' if hard else ('MATCH_EXCEPT_DELIBERATE' if diff else 'MATCH'))
    return not hard and not rep['apply_failed']


def open_snapshot(path):
    opened = bpy.ops.wm.open_mainfile(filepath=str(path), use_scripts=False, load_ui=False)
    if 'FINISHED' not in opened or Path(bpy.data.filepath).resolve() != path.resolve():
        raise RuntimeError(f'cannot open {path}')
    return snap_scene(bpy.context.scene)


def audit_target(args, rep):
    path = args.blend
    original = open_snapshot(path)
    rep['env']['target'] = {'path': str(path), 'file_scene': original}
    if not args.apply:
        return compare(rep, original)

    base = rep['env']['startup_scene']
    keep = rep['kept_deliberately']
    for key, want in base.items():
        if key.startswith('_') or key in keep or key in rep['excluded'] or is_non_setting(key):
            continue
        if matches(key, original.get(key), want):
            continue
        try:
            set_path(bpy.context.scene, key, want)
            rep['applied'][key] = want
        except Exception as exc:
            rep['apply_failed'][key] = f'{type(exc).__name__}: {exc}'

    def verified(cur):
        valid = compare(rep, cur)
        changed = [k for k in keep if k in original and not matches(k, original[k], cur.get(k))]
        if changed:
            raise RuntimeError('kept settings changed: ' + ', '.join(changed))
        return valid

    if not verified(snap_scene(bpy.context.scene)):
        return False

    dest = args.output_blend
    # 同目录临时副本保留 Blender 相对引用的基准目录；最终发布不得替换新出现的文件。
    staged = dest.with_name(f'.audit-{uuid4().hex}.blend')
    if os.path.lexists(staged):
        raise FileExistsError(staged)
    if 'FINISHED' not in bpy.ops.wm.save_as_mainfile(filepath=str(staged), copy=True, relative_remap=True):
        raise RuntimeError('saving the candidate failed')
    if staged.is_symlink() or not staged.is_file() or staged.stat().st_size == 0:
        raise RuntimeError('no valid saved candidate')
    saved = staged.lstat()
    try:
        reopened = open_snapshot(staged)
        rep['env']['reopened_scene'] = reopened
        if not verified(reopened):
            return False
        if not os.path.samestat(saved, staged.lstat()):
            raise RuntimeError('candidate changed while reopening')
        if os.name == 'nt':
            staged.rename(dest)  # Windows rename refuses an existing path.
        else:
            os.link(staged, dest)
        rep['verified_output'] = str(dest)
        return True
    finally:
        if os.path.lexists(staged) and os.path.samestat(saved, staged.lstat()):
            staged.unlink()


def json_value(value):
    """报告保留异常数值证据，不输出非标准 JSON 数字。"""
    if isinstance(value, float) and not math.isfinite(value):
        return str(value)
    if isinstance(value, dict):
        return {k: json_value(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [json_value(v) for v in value]
    return value


def main():
    args = parse_args()
    base = snap_scene(bpy.context.scene)
    rep = {
        'info': {'blender_version': bpy.app.version_string,
                 'factory_startup_active': bool(bpy.app.factory_startup),
                 'user_config_dir': bpy.utils.user_resource('CONFIG')},
        'env': {'preferences': snap_prefs(), 'startup_scene': base},
        'counts': base.get('_counter', {}), 'applied': {}, 'apply_failed': {},
        'kept_deliberately': sorted({k.strip() for k in args.keep.split(',') if k.strip()}),
        'excluded': sorted(EXCLUDE_DEFAULT | {k.strip() for k in args.exclude.split(',') if k.strip()}),
        'diff_all': {}, 'diff_hard': {}, 'ignored_non_settings': {},
        'quantized_after_apply': {}, 'extra_keys_in_file': None,
        'verified_output': None, 'verdict': 'NO_TARGET',
    }
    try:
        ok = not args.blend or audit_target(args, rep)
    except Exception as exc:
        rep.update(verdict='ERROR', error=f'{type(exc).__name__}: {exc}')
        ok = False
    text = json.dumps(json_value(rep), ensure_ascii=False, indent=2, allow_nan=False)
    print('[SETTINGS] ' + text, flush=True)
    if args.out:
        try:
            with args.out.open('x', encoding='utf-8') as fh:
                fh.write(text + '\n')
        except OSError as exc:
            print(f'cannot create report: {exc}', file=sys.stderr)
            ok = False
    if not ok:
        sys.exit(2)


main()
