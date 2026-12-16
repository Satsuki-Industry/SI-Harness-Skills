"""按已确认的输入编码与显示要求核对工程；默认只读，不推定 OCIO 配置。

blender --background <源.blend> --python-exit-code 2 --python fix_colorspace.py -- [选项]
  输入：--clip <MovieClip 名> 或 --image <影片或序列 Image 名>（均可重复）
        与 --video-colorspace <输入编码> 配套。一次仅指定一种输入编码。
  显示：--view-transform <显示变换> 仅针对当前活动场景，与输入独立。
  交付：仅在独占的后台进程中使用 --apply --save <新的.blend>。
  预览：省略交付参数或使用 --dry。预览不试写动态枚举，不代表技术或视觉通过。

目标是数据块而非某个节点；应用前须核实所有共享用户均在授权范围内。
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import stat
import sys
import tempfile

import bpy


class Once(argparse.Action):
    def __call__(self, parser, namespace, values, option_string=None):
        if getattr(namespace, self.dest) is not None:
            parser.error(f'重复参数：{option_string}')
        setattr(namespace, self.dest, values)


def parse_args():
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument('--clip', action='append', default=[])
    parser.add_argument('--image', action='append', default=[])
    parser.add_argument('--video-colorspace', action=Once)
    parser.add_argument('--view-transform', action=Once)
    parser.add_argument('--save', action=Once, type=Path)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument('--apply', action='store_true')
    mode.add_argument('--dry', action='store_true')
    args = parser.parse_args(sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else [])
    if bool(args.clip or args.image) != (args.video_colorspace is not None):
        parser.error('输入编码须同时明确 --clip 或 --image 及 --video-colorspace')
    for names in (args.clip, args.image):
        if len(set(names)) != len(names):
            parser.error('同一类型内不得重复选择同一数据块')
    if any(v is not None and not v.strip() for v in (*args.clip, *args.image, args.video_colorspace, args.view_transform)):
        parser.error('名称与色彩值不能为空')
    if args.apply != bool(args.save):
        parser.error('写入须同时指定 --apply 和 --save；只读预览不接受输出路径')
    if args.apply and not (args.video_colorspace or args.view_transform):
        parser.error('未指定任何色彩变更')
    return args


def inputs():
    for clip in bpy.data.movieclips:
        yield 'clip', clip
    for image in bpy.data.images:
        if image.source in ('MOVIE', 'SEQUENCE', 'FILE', 'TILED'):
            yield 'image', image


def snapshot():
    """Only plain values survive reopening a .blend; never reuse stale RNA handles."""
    values = {}
    for kind, block in inputs():
        key = (kind, block.name, 'name')
        if key in values:
            raise ValueError(f'同类型输入名称不唯一：{kind} {block.name!r}')
        values[key] = block.colorspace_settings.name
    for scene in bpy.data.scenes:
        for attr in ('view_transform', 'look', 'exposure', 'gamma'):
            key = ('scene', scene.name, attr)
            if key in values:
                raise ValueError(f'场景名称不唯一：{scene.name!r}')
            values[key] = getattr(scene.view_settings, attr)
        values['scene', scene.name, 'display_device'] = scene.display_settings.display_device
    return values


def selection(args):
    available = {(kind, block.name): block for kind, block in inputs()}
    changes = []
    for kind, names in [('clip', args.clip), ('image', args.image)]:
        for name in names:
            block = available.get((kind, name))
            if block is None or (kind == 'image' and block.source not in ('MOVIE', 'SEQUENCE')):
                raise ValueError(f'找不到指定的影片或序列：{kind} {name!r}')
            if block.library is not None:
                raise ValueError(f'不处理链接素材：{kind} {name!r}')
            changes.append(((kind, name, 'name'), block.colorspace_settings, args.video_colorspace))
    if args.view_transform:
        scene = bpy.context.scene
        if scene.library is not None:
            raise ValueError('不处理链接场景')
        changes.append((('scene', scene.name, 'view_transform'), scene.view_settings, args.view_transform))
    return changes


def verify(expected):
    actual = snapshot()
    mismatches = [k for k in expected.keys() | actual.keys()
                  if k not in actual or k not in expected or expected[k] != actual[k]]
    if mismatches:
        raise ValueError(f'色彩设置回读不符：{mismatches}')


def checked_paths(target):
    if not bpy.app.background or not bpy.data.filepath or bpy.data.is_dirty:
        raise ValueError('须在独立后台进程中加载已保存且无未保存改动的源工程')
    source = Path(bpy.data.filepath).resolve(strict=True)
    if not source.is_file() or source.suffix.lower() != '.blend':
        raise ValueError('源文件须为实际 .blend 工程')
    reserved = os.path.isreserved(target.name) if hasattr(os.path, 'isreserved') else target.is_reserved()
    if target.suffix.lower() != '.blend' or ':' in target.name or reserved:
        raise ValueError('须指定新的 .blend 输出路径')
    target = target.parent.resolve(strict=True) / target.name
    if target == source or os.path.lexists(target):
        raise ValueError('不得覆盖源文件、已有输出或链接')
    return source, target


def digest(path):
    info = path.lstat()
    if (not stat.S_ISREG(info.st_mode) or not info.st_size or
            getattr(info, 'st_file_attributes', 0) & 0x400):
        raise ValueError(f'不是非空普通工程文件：{path}')
    h = hashlib.sha256()
    with path.open('rb') as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b''):
            h.update(chunk)
    return info.st_dev, info.st_ino, h.hexdigest()


def reopen(path, expected):
    result = bpy.ops.wm.open_mainfile(filepath=str(path), load_ui=False, use_scripts=False)
    if 'FINISHED' not in result or Path(bpy.data.filepath).resolve() != path:
        raise RuntimeError(f'重开失败：{path}')
    verify(expected)


def apply_copy(args, before, changes):
    source, target = checked_paths(args.save)
    baseline = digest(source)
    expected = before.copy()
    staged = None
    candidate = None
    try:
        try:
            for key, settings, wanted in changes:
                if before[key] != wanted:
                    setattr(settings, key[2], wanted)
                expected[key] = wanted
            verify(expected)
            # Stage beside the final output so remapped relative media references stay valid.
            with tempfile.NamedTemporaryFile(prefix='.color-', suffix='.blend', dir=target.parent) as handle:
                staged = Path(handle.name)
            result = bpy.ops.wm.save_as_mainfile(filepath=str(staged), copy=True, relative_remap=True,
                                                check_existing=False)
            if 'FINISHED' not in result:
                raise RuntimeError('工程副本保存失败')
            candidate = digest(staged)
            reopen(staged, expected)
        finally:
            # Reload the previously clean baseline even after a setter fails or silently clamps.
            reopen(source, before)
        if digest(source) != baseline or digest(staged) != candidate:
            raise RuntimeError('源文件或候选已变化，停止发布')
        # Hard-link creation is exclusive: even a concurrent writer cannot be overwritten.
        os.link(staged, target)
    finally:
        if staged is not None and os.path.lexists(staged):
            info = staged.lstat()
            if candidate is not None and candidate[:2] != (info.st_dev, info.st_ino):
                raise RuntimeError(f'临时文件已被替换，保留现场：{staged}')
            staged.unlink()
    return target


def main():
    args = parse_args()
    before = snapshot()
    changes = selection(args)
    print('[FIX] ' + json.dumps({'mode': 'apply' if args.apply else 'read-only',
                                 'scene': bpy.context.scene.name,
                                 'current': [[*k, v] for k, v in before.items()],
                                 'requested': [[*k, v] for k, _, v in changes]}, ensure_ascii=False), flush=True)
    if args.apply:
        target = apply_copy(args, before, changes)
        print(f'[FIX] 已重开核对输入编码与场景显示设置：{target}；未验证视觉效果。', flush=True)


if __name__ == '__main__':
    try:
        main()
    except Exception as exc:
        print(f'[FIX] FAIL: {type(exc).__name__}: {exc}', file=sys.stderr, flush=True)
        raise SystemExit(2) from exc
