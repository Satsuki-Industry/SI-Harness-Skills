"""Verify scene timing; write only a verified, new Blender copy in background mode.

blender --background <in.blend> --python-exit-code 2 --python sync_scene_timing.py --
    [--out <new.blend>] [--report <new.json>] [--fps 29.97] [--start 1] [--end 97]

Frame arguments use inclusive scene frames. Without --out this is a read-only check.
This timing gate does not certify tracking, camera movement, or visual quality.
"""
import argparse
import json
import math
import os
from pathlib import Path
import sys
import uuid

import bpy


# MovieClip.fps and RenderSettings.fps_base use single precision. Compare rates,
# not the integer fps numerator; do not silently accept 30 in place of 29.97.
RATE_TOLERANCE = 2e-6


def require(ok, message):
    if not ok:
        raise ValueError(message)


def parse_args():
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument('--out', type=Path)
    parser.add_argument('--report', type=Path)
    parser.add_argument('--fps', type=float)
    parser.add_argument('--start', type=int)
    parser.add_argument('--end', type=int)
    return parser.parse_args(sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else [])


def select_clip(scene):
    active = scene.active_clip
    bound = None
    if scene.camera:
        for constraint in scene.camera.constraints:
            if constraint.type != 'CAMERA_SOLVER' or constraint.mute:
                continue
            clip = active if constraint.use_active_clip else constraint.clip
            require(clip is not None, 'Camera Solver 未绑定有效素材，不能按顺序推断')
            require(bound is None or bound == clip, '多个 Camera Solver 指向不同素材')
            bound = clip
    if bound is not None:
        return bound
    if active is not None:
        return active
    clips = bpy.data.movieclips
    require(len(clips) <= 1, '多个素材且无明确绑定或活动素材')
    return clips[0] if clips else None


def clip_info(scene):
    clip = select_clip(scene)
    if clip is None:
        return None
    size = list(clip.size)
    require(len(size) == 2 and min(size) > 0 and clip.frame_duration > 0, '素材分辨率或帧数无效')
    require(math.isfinite(clip.fps) and clip.fps >= 0, '素材帧率无效')
    info = {'name': clip.name, 'fps': clip.fps, 'frames': clip.frame_duration,
            'frame_start': clip.frame_start, 'size': size}
    # A relative path may change when the copy is remapped. Compare the
    # resolved source instead of assuming equal dimensions imply identity.
    if getattr(clip, 'filepath', ''):
        info['path'] = str(Path(bpy.path.abspath(clip.filepath, library=clip.library)).resolve())
    return info


def target_for(opts, clip):
    rate = clip['fps'] if clip else None
    if opts.fps is not None:
        require(math.isfinite(opts.fps) and opts.fps > 0, '--fps 须为正有限数')
        require(not rate or math.isclose(rate, opts.fps, rel_tol=RATE_TOLERANCE),
                '--fps 与素材帧率冲突，不能作为变速授权')
    rate = rate or opts.fps
    require(rate, '无法确定目标帧率，请核实并指定 --fps')
    first = clip['frame_start'] if clip else 1
    last = first + clip['frames'] - 1 if clip else None
    start = opts.start if opts.start is not None else first
    end = opts.end if opts.end is not None else last
    require(end is not None and start <= end, '缺少结束帧或起止帧顺序错误')
    require(not clip or first <= start <= end <= last, '所选范围超出素材可用区间')
    return {'effective_fps': rate, 'frame_start': start, 'frame_end': end}


def snapshot(scene):
    r = scene.render
    return {'fps': r.fps, 'fps_base': r.fps_base, 'effective_fps': r.fps / r.fps_base,
            'frame_start': scene.frame_start, 'frame_end': scene.frame_end,
            'resolution': [r.resolution_x, r.resolution_y, r.resolution_percentage,
                           r.pixel_aspect_x, r.pixel_aspect_y],
            'engine': r.engine, 'film_transparent': bool(r.film_transparent)}


def align(scene, target, clip):
    r = scene.render
    rate = target['effective_fps']
    if not math.isclose(r.fps / r.fps_base, rate, rel_tol=RATE_TOLERANCE):
        r.fps = max(1, round(rate))
        r.fps_base = r.fps / rate
    scene.frame_start = target['frame_start']
    scene.frame_end = target['frame_end']
    if not scene.frame_start <= scene.frame_current <= scene.frame_end:
        scene.frame_set(scene.frame_start)
    if clip:
        r.resolution_x, r.resolution_y = clip['size']
        r.resolution_percentage = 100
        r.pixel_aspect_x = r.pixel_aspect_y = 1.0


def verify(scene, report, phase):
    target, clip = report['target'], report.get('clip')
    actual = report[phase] = snapshot(scene)
    checks = report['checks']

    def check(name, ok, detail):
        checks.append({'name': name, 'phase': phase, 'pass': ok, 'detail': str(detail)})

    check('素材绑定与规格', clip_info(scene) == clip, clip)
    check('有效帧率', math.isclose(actual['effective_fps'], target['effective_fps'],
                                rel_tol=RATE_TOLERANCE), actual['effective_fps'])
    check('目标帧范围', all(actual[k] == target[k] for k in ('frame_start', 'frame_end')), target)
    check('引擎 = CYCLES', actual['engine'] == 'CYCLES', actual['engine'])
    if clip:
        check('素材分辨率与方形像素', actual['resolution'] == [*clip['size'], 100, 1.0, 1.0],
              actual['resolution'])
    failed = [row['name'] for row in checks if not row['pass']]
    require(not failed, f"{phase} 验证失败: {', '.join(failed)}")


def save_verified(out, report):
    # Stage beside the destination: Blender's relative paths must not acquire
    # an extra directory component when the verified file is published.
    out.parent.mkdir(parents=True, exist_ok=True)
    parent = out.parent.resolve(strict=True)
    candidate = parent / ('.timing-' + uuid.uuid4().hex + '.blend')
    require(not os.path.lexists(candidate), '临时候选路径已存在')
    saved = bpy.ops.wm.save_as_mainfile(filepath=str(candidate), copy=True, relative_remap=True)
    require('FINISHED' in saved and candidate.is_file() and candidate.stat().st_size > 0,
            '候选保存未完成')
    original = candidate.lstat()
    require(not candidate.is_symlink() and original.st_nlink == 1, '候选不得为链接')
    try:
        opened = bpy.ops.wm.open_mainfile(filepath=str(candidate), use_scripts=False)
        require('FINISHED' in opened and Path(bpy.data.filepath).resolve() == candidate,
                '重开目标与候选不符')
        verify(bpy.context.scene, report, 'reopened')
        require(os.path.samestat(original, candidate.lstat()), '候选身份已改变')
        # Hard-link creation fails if another writer has claimed the name. Do
        # not fall back to overwrite-capable replace, even on unsupported FSes.
        os.link(candidate, parent / out.name)
        report['output'] = str(parent / out.name)
    finally:
        # Never remove another writer's file or any user-provided path.
        if (candidate.resolve() == candidate and candidate.parent == parent
                and os.path.samestat(original, candidate.lstat())):
            candidate.unlink()


def run(opts, report):
    scene = bpy.context.scene
    before = report['before'] = snapshot(scene)
    clip = clip_info(scene)
    if clip:
        report['clip'] = clip
    report['rate_source'] = 'clip' if clip and clip['fps'] else 'explicit'
    report['target'] = target_for(opts, clip)
    report['film_transparent'] = before['film_transparent']
    report['tracking_verified'] = False
    if opts.out:
        require(bpy.app.background and not bpy.data.is_dirty, '写入仅允许在独立后台打开的未改动工程执行')
        require(before['engine'] == 'CYCLES', '合成时序检查需要 CYCLES')
        align(scene, report['target'], clip)
    verify(scene, report, 'after')
    report['resolution'] = {'before': before['resolution'], 'after': report['after']['resolution']}
    if opts.out:
        save_verified(opts.out, report)


def main():
    opts = parse_args()
    report = {'blend': bpy.data.filepath, 'verdict': 'FAIL', 'checks': [],
              'mode': 'new-copy' if opts.out else 'check-only'}
    stream = None
    try:
        require(bpy.data.filepath, '未打开工程：输入文件须位于 -- 之前')
        source = Path(bpy.data.filepath).resolve(strict=True)
        if opts.out and opts.report:
            out, receipt = opts.out.resolve(), opts.report.resolve()
            require(not out.is_relative_to(receipt) and not receipt.is_relative_to(out),
                    '工程与报告路径必须独立')
        for dest, suffix in ((opts.out, '.blend'), (opts.report, '.json')):
            if dest is not None:
                require(dest.suffix.lower() == suffix, f'目标扩展名须为 {suffix}')
                require(dest.resolve() != source and not os.path.lexists(dest), f'不得覆盖已有文件: {dest}')
        if opts.report:
            opts.report.parent.mkdir(parents=True, exist_ok=True)
            stream = opts.report.open('x', encoding='utf-8')
        run(opts, report)
        report['verdict'] = 'PASS'
    except Exception as exc:
        report['error'] = f'{type(exc).__name__}: {exc}'
    report['log'] = [report.get('error', report['verdict'])]
    if stream:
        with stream:
            json.dump(report, stream, ensure_ascii=False, indent=2, allow_nan=False)
    print('[T] ' + json.dumps(report, ensure_ascii=False), flush=True)
    if report['verdict'] != 'PASS':
        sys.exit(2)


if __name__ == '__main__':
    main()
