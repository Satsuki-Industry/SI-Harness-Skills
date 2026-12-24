"""Static blocking review. Only explicit build_scene(data) creates Blender data."""
import argparse
import itertools
import json
import math
from pathlib import Path
import sys
from xml.etree import ElementTree as ET


def _require(condition, message):
    if not condition:
        raise ValueError(message)


def _vector(v, size):
    return (isinstance(v, list) and len(v) == size and
            all(type(x) in (float, int) and -10000 <= x <= 10000 for x in v))


def _entry(eye, delta, box):
    """First intersection on the segment eye + t * delta, or infinity."""
    lo, hi = 0., 1.
    for e, d, c, size in zip(eye, delta, box, box[3:]):
        a, b = c - size / 2 - e, c + size / 2 - e
        if not d:
            if not a <= 0 <= b:
                return math.inf
            continue
        near, far = sorted((a / d, b / d))
        lo, hi = max(lo, near), min(hi, far)
        if lo > hi:
            return math.inf
    return lo


def _corners(delta, dims, lens, offset=(0, 0, 0)):
    # Camera looks along local -Z, with projected world Z as up.
    dx, dy, dz = delta
    horizontal, distance = math.hypot(dx, dy), math.hypot(*delta)
    _require(horizontal > 1e-6, 'vertical or undefined view')
    right = (dy / horizontal, -dx / horizontal, 0.)
    up = (-dx * dz / horizontal / distance, -dy * dz / horizontal / distance, horizontal / distance)
    points = []
    for signs in itertools.product((-1, 1), repeat=3):
        ray = [d + s * w / 2 + o for d, s, w, o in zip(delta, signs, dims, offset)]
        depth = sum(r * d for r, d in zip(ray, delta)) / distance
        if not .01 < depth < 100000:
            return []
        scale = lens / (36 * depth)
        x = scale * sum(r * u for r, u in zip(ray, right))
        y = scale * sum(r * u for r, u in zip(ray, up)) * 16 / 9
        points.append((x, y))
    return points


def _project(delta, dims, lens):
    points = _corners(delta, dims, lens)
    if not points:
        return None, 'clip'
    ys = [y for _, y in points]
    return max(ys) - min(ys), 'crop' if any(abs(p) > .5 for xy in points for p in xy) else None


def _rate(fps):
    if type(fps) is int and 1 <= fps <= 120:
        return fps, 1.0
    for nominal in (24, 30, 48, 60, 120):
        if fps == f'{nominal * 1000}/1001':
            return nominal, 1.001
    raise ValueError('fps')


def plan(data):
    """Validate a single continuous edit, retaining authored order and cut frames."""
    _require(isinstance(data, dict) and set(data) == {'fps', 'axis', 'boxes', 'shots'}, 'plan fields')
    fps, axis, boxes, shots = (data[k] for k in ('fps', 'axis', 'boxes', 'shots'))
    nominal, base = _rate(fps)
    _require(isinstance(boxes, dict) and isinstance(shots, list) and shots, 'boxes/shots')
    for name, box in boxes.items():
        _require(isinstance(name, str) and name.strip() and _vector(box, 6) and min(box[3:]) >= .001, 'box')
    _require(isinstance(axis, list) and len(axis) == 2 and
             all(isinstance(k, str) and k in boxes for k in axis), 'axis')
    a, b = (boxes[k] for k in axis)
    ax, ay = b[0] - a[0], b[1] - a[1]
    span = math.hypot(ax, ay)
    _require(span > 1e-6, 'axis has no horizontal length')
    issues, rows, seen = [], [], set()
    last_side, end = 0, 0
    for shot in shots:
        _require(isinstance(shot, dict) and set(shot) == {'id', 'target', 'eye', 'lens', 'start', 'end'}, 'shot fields')
        name, target, eye, lens = (shot[k] for k in ('id', 'target', 'eye', 'lens'))
        _require(isinstance(name, str) and name.strip() and name.isprintable() and name not in seen, 'shot id')
        seen.add(name)
        _require(isinstance(target, str) and target in boxes and _vector(eye, 3), f'{name}:target/eye')
        _require(type(lens) in (int, float) and 1 <= lens <= 1000, f'{name}:lens')
        start, stop = shot['start'], shot['end']
        _require(type(start) is type(stop) is int and 1 <= start <= stop <= 1048574, f'{name}:frames')
        if start != end + 1:
            issues.append(f'{name}:cut')
        end = stop
        side = (ax * (eye[1] - a[1]) - ay * (eye[0] - a[0])) / span
        if abs(side) < 1e-6:
            issues.append(f'{name}:on_axis')
        else:
            if last_side * side < 0:
                issues.append(f'{name}:axis_flip')
            last_side = side
        box = boxes[target]
        delta = [c - e for c, e in zip(box, eye)]
        height, problem = _project(delta, box[3:], lens)
        if problem:
            issues.append(f'{name}:{problem}')
        front = _entry(eye, delta, box)
        for key, other in boxes.items():
            if key != target and _entry(eye, delta, other) <= front:
                issues.append(f'{name}:blocked:{key}')
        rows.append({**shot, 'aim': box[:3], 'height_fraction': height, 'axis_offset_m': side})
    return {'issues': issues, 'shots': rows, 'seconds': end * base / nominal if not issues else None}


def storyboard(data):
    """Standalone, script-free SVG: timed wireframe cuts plus a static contact sheet."""
    report = plan(data)
    _require(not report['issues'], str(report['issues']))
    nominal, base = _rate(data['fps'])
    n = len(report['shots'])
    height = 594 + 226 * ((n + 2) // 3)
    svg = ET.Element('svg', xmlns='http://www.w3.org/2000/svg', viewBox=f'0 0 960 {height}',
                     width='960', height=str(height), fill='#f4f2e9', **{'font-family': 'sans-serif'})
    add = ET.SubElement
    add(svg, 'rect', width='960', height=str(height), fill='#101820')
    defs = add(svg, 'defs')
    for i, shot in enumerate(report['shots']):
        ref = f'board{i}'
        card = add(defs, 'g', id=ref)
        frame = add(card, 'svg', width='960', height='540', overflow='hidden')
        add(frame, 'rect', width='960', height='540', fill='#1e2c38')
        add(frame, 'path', d='M320 0V540 M640 0V540 M0 180H960 M0 360H960', stroke='#364651')
        aim = shot['aim']
        delta = [a - e for a, e in zip(aim, shot['eye'])]
        for key, box in data['boxes'].items():
            points = _corners(delta, box[3:], shot['lens'], [c - a for c, a in zip(box, aim)])
            if not points:
                continue
            coords = [f'{480 + 960*x:.2f},{270 - 540*y:.2f}' for x, y in points]
            edges = [f'M{coords[k]}L{coords[k + bit]}' for k in range(8) for bit in (1, 2, 4) if not k & bit]
            add(frame, 'path', d=' '.join(edges), fill='none', stroke='#ffc46b' if key == shot['target'] else '#80c6ca',
                **{'stroke-width': '4'})
        label = f"{shot['id']}   /   {shot['start']}–{shot['end']}   /   {shot['lens']} mm"
        add(card, 'text', x='16', y='577', **{'font-size': '29'}).text = label
        live = add(svg, 'use', href='#' + ref, visibility='hidden')
        add(live, 'set', attributeName='visibility', to='visible',
            begin=f"{(shot['start'] - 1) * base / nominal:.9f}s",
            dur=f"{(shot['end'] - shot['start'] + 1) * base / nominal:.9f}s",
            fill='freeze' if i == n - 1 else 'remove')
        add(svg, 'use', href='#' + ref, transform=f'translate({10 + i%3*320} {600 + i//3*226}) scale(.3125)')
    return ET.tostring(svg, encoding='unicode')


def build_scene(data):
    """Blender only, in a disposable session. Never switch, render or save."""
    report = plan(data)
    _require(not report['issues'], str(report['issues']))
    import bpy
    from mathutils import Vector

    if bpy.app.is_job_running('RENDER'):
        raise RuntimeError('render busy')
    scene = bpy.data.scenes.new('Previs')
    render = scene.render
    render.fps, render.fps_base = _rate(data['fps'])
    render.resolution_x, render.resolution_y, render.resolution_percentage = 1920, 1080, 100
    render.pixel_aspect_x = render.pixel_aspect_y = 1.0
    scene.frame_start, scene.frame_end = 1, report['shots'][-1]['end']
    vertices = [(x, y, z) for z in (-.5, .5) for x, y in [(-.5,-.5),(.5,-.5),(.5,.5),(-.5,.5)]]
    faces = [(3,2,1,0), (4,5,6,7), (0,1,5,4), (1,2,6,5), (2,3,7,6), (3,0,4,7)]
    for name, box in data['boxes'].items():
        mesh = bpy.data.meshes.new(name)
        mesh.from_pydata(vertices, [], faces)
        mesh.update()
        obj = bpy.data.objects.new(name, mesh)
        scene.collection.objects.link(obj)
        obj.location, obj.scale = box[:3], box[3:]
    for shot in report['shots']:
        cam = bpy.data.cameras.new(shot['id'])
        cam.sensor_fit, cam.sensor_width, cam.lens = 'HORIZONTAL', 36., shot['lens']
        cam.clip_start, cam.clip_end = .01, 100000.
        obj = bpy.data.objects.new(shot['id'], cam)
        scene.collection.objects.link(obj)
        obj.location = shot['eye']
        obj.rotation_mode = 'QUATERNION'
        obj.rotation_quaternion = (Vector(shot['aim']) - obj.location).to_track_quat('-Z', 'Y')
        scene.timeline_markers.new(shot['id'], frame=shot['start']).camera = obj
        if shot['start'] == 1:
            scene.camera = obj
    return scene


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('table', type=Path)
    parser.add_argument('--svg', action='store_true', help='timed SVG on stdout instead of JSON')
    args = parser.parse_args()
    try:
        data = json.loads(args.table.read_text(encoding='utf-8-sig'))
        if args.svg:
            sys.stdout.buffer.write(storyboard(data).encode('utf-8'))
            return 0
        report = plan(data)
    except (OSError, ValueError) as error:
        parser.error(str(error))
    print(json.dumps(report, ensure_ascii=False, allow_nan=False))
    return int(bool(report['issues']))


if __name__ == '__main__':
    raise SystemExit(main())
