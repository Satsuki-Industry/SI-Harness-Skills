"""
在 --background 下构造 CLIP_EDITOR 上下文，使 bpy.ops.clip.* 可用。

背景
----
`bpy.ops.clip.detect_features` / `track_markers` / `solve_camera` 等算子的
`poll()` 要求上下文中存在 `type == 'CLIP_EDITOR'` 的 area 与 WINDOW region。
而 `--background --factory-startup` 的默认布局只有
PROPERTIES / OUTLINER / DOPESHEET_EDITOR / VIEW_3D，因此这些算子在无头模式下
会直接以 "context is incorrect" 失败。

实测结论（Blender 4.5.2 LTS，2026-09-23）
----------------------------------------
- `bpy.data.screens.new()` **不存在** → 无法新建 Screen。
- 但 `Area.type` 在无头模式下**可写**：把现有的某个 area 直接改成
  `'CLIP_EDITOR'` 是可行的（不涉及 UI 重绘）。
- 改完后 `area.spaces.active` 就是一个 `SpaceClip`，可设 `mode='TRACKING'`
  与 `clip=<MovieClip>`。
- 用完必须**还原 area.type**，否则后续保存的 .blend 布局会被污染。

用法
----
    import clip_context
    ctx = clip_context.acquire(clip)          # 返回 temp_override 的 kwargs
    with bpy.context.temp_override(**ctx):
        bpy.ops.clip.detect_features(...)
    clip_context.release(ctx)                 # 还原 area.type

本模块可被任何需要 clip operator 的脚本复用，不要在各脚本里重复实现。
"""

import bpy

_STATE = {}


def _log(m):
    print(f"[CLIPCTX] {m}", flush=True)


def acquire(clip, prefer_types=("VIEW_3D", "DOPESHEET_EDITOR", "OUTLINER", "PROPERTIES")):
    """把当前 screen 的一个 area 临时改成 CLIP_EDITOR，返回 temp_override kwargs。

    失败返回 None（调用方应回退到纯数据 API 或报错）。
    """
    wm = bpy.context.window_manager
    if not wm.windows:
        _log("no window available")
        return None
    win = wm.windows[0]
    screen = win.screen

    # 选一个最适合被"借走"的 area（优先非主视图区，减少污染；这里按偏好顺序）
    areas = list(screen.areas)
    if not areas:
        _log("screen has no areas")
        return None

    chosen = None
    for want in prefer_types:
        chosen = next((a for a in areas if a.type == want), None)
        if chosen is not None:
            break
    if chosen is None:
        chosen = areas[-1]

    original_type = chosen.type
    try:
        chosen.type = "CLIP_EDITOR"
    except Exception as e:
        _log(f"area.type -> CLIP_EDITOR failed: {e}")
        return None

    if chosen.type != "CLIP_EDITOR":
        _log(f"area.type ended up {chosen.type!r} (write ignored)")
        return None

    region = next((r for r in chosen.regions if r.type == "WINDOW"), None)
    if region is None:
        _log("no WINDOW region in borrowed area")
        try:
            chosen.type = original_type
        except Exception:
            pass
        return None

    sp = chosen.spaces.active
    if sp is None:
        _log("borrowed area has no active space")
        try:
            chosen.type = original_type
        except Exception:
            pass
        return None

    # 配置 space
    for attr, value in (("mode", "TRACKING"), ("clip", clip)):
        try:
            setattr(sp, attr, value)
        except Exception as e:
            _log(f"space.{attr} set failed: {e}")

    ctx = {
        "window": win,
        "screen": screen,
        "area": chosen,
        "region": region,
        "space_data": sp,
    }
    _STATE[id(ctx)] = (chosen, original_type)

    _log(f"clip context ready: borrowed {original_type} -> CLIP_EDITOR, "
         f"mode={getattr(sp, 'mode', None)}, "
         f"clip={getattr(getattr(sp, 'clip', None), 'name', None)}")
    return ctx


def release(ctx):
    """还原被借走的 area.type。"""
    if not ctx:
        return
    entry = _STATE.pop(id(ctx), None)
    if entry is None:
        return
    area, original_type = entry
    try:
        area.type = original_type
        _log(f"restored area -> {original_type}")
    except Exception as e:
        _log(f"area restore failed (non-fatal): {e}")


def clip_ops_available():
    """快速自检：当前 screen 是否存在可作为 CLIP_EDITOR 的 area。"""
    wm = bpy.context.window_manager
    if not wm.windows:
        return False
    return len(list(wm.windows[0].screen.areas)) > 0
