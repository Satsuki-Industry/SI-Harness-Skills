"""Split an equal-cell asset sheet without resizing or visual approval.

A fresh output directory and explicit object IDs prevent accidental replacement.
Quad order is top-left, top-right, bottom-left, bottom-right. Dual order is
front, declared object-side (NOT the side of the sheet). No network is used.
"""
from __future__ import annotations

import argparse
import hashlib
from io import BytesIO
import json
from pathlib import Path
import re

from PIL import Image, ImageOps


def sha256(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def read_sheet(source):
    data = source.read_bytes()
    with Image.open(BytesIO(data)) as original:
        # Pillow exposes 16-bit color PNGs as 8-bit RGB(A) even before a
        # conversion is requested. Check IHDR's bit depth and color type.
        if original.format == "PNG" and data[24] == 16 and data[25] != 0:
            raise ValueError("lossless 16-bit color PNG cropping is unavailable")
        if (original.format == "TIFF" and original.mode in {"RGB", "RGBA", "LA"}
                and max(original.tag_v2.get(258, (8,))) > 8):  # BitsPerSample
            raise ValueError("lossless high-depth color TIFF cropping is unavailable")
        image = ImageOps.exif_transpose(original)
        if image.mode in {"I;16B", "I;16L"}:
            # A direct endian-mode conversion can clamp samples to 255.
            image = image.convert("I").convert("I;16")
        elif image.mode == "I" and original.format == "PNG":
            image = image.convert("I;16")  # Older Pillow decodes 16-bit PNG as I.
        elif image.mode not in {"1", "P", "L", "LA", "I;16", "RGB", "RGBA"}:
            raise ValueError(f"no lossless PNG crop for image mode {image.mode}")
    return image, hashlib.sha256(data).hexdigest()


def split_sheet(source, output, *, layout, object_ids, side=None, gutter=0):
    source, output = Path(source).resolve(), Path(output).resolve()
    if layout not in {"quad", "dual"}:
        raise ValueError("layout must be quad or dual")
    count = 4 if layout == "quad" else 1
    if (not 1 <= len(object_ids) <= count or len(set(object_ids)) != len(object_ids)
            or any(not isinstance(name, str) or not re.fullmatch(r"[a-z0-9_]+", name)
                   or re.fullmatch(r"con|prn|aux|nul|com[1-9]|lpt[1-9]", name) for name in object_ids)):
        raise ValueError("unique safe object IDs required (quad: 1..4; dual: 1)")
    if (layout == "dual" and side not in {"left", "right"}) or (layout == "quad" and side is not None):
        raise ValueError("dual requires the object's left/right side; quad has no side")
    if isinstance(gutter, bool) or not isinstance(gutter, int) or gutter < 0:
        raise ValueError("gutter must be a nonnegative integer")
    if output.exists():
        raise ValueError("output must be a new directory")
    image, before = read_sheet(source)
    width, height = image.size
    rows = 2 if layout == "quad" else 1
    if width % 2 or height % rows:
        raise ValueError("equal-cell layout requires divisible pixel dimensions")
    cell_w, cell_h = width // 2, height // rows
    if 2 * gutter >= min(cell_w, cell_h):
        raise ValueError("gutter would remove a complete cell")
    jobs = []
    for index in range(len(object_ids) if layout == "quad" else 2):
        col, row = index % 2, index // 2
        bbox = [col * cell_w + gutter, row * cell_h + gutter,
                (col + 1) * cell_w - gutter, (row + 1) * cell_h - gutter]
        object_id = object_ids[index] if layout == "quad" else object_ids[0]
        view = None if layout == "quad" else ("front" if index == 0 else side)
        # Preserve the established generic side filename; view_key carries semantics.
        filename = object_id + ("" if view is None else "_front" if index == 0 else "_side") + ".png"
        jobs.append((bbox, object_id, view, filename))
    if sha256(source) != before:
        raise ValueError("source changed while reading")
    output.mkdir(parents=True, exist_ok=False)
    records = []
    for bbox, object_id, view, filename in jobs:
        target = output / filename
        image.crop(bbox).save(target, format="PNG")
        records.append({"object_id": object_id, "cell": len(records) + 1,
                        "view_key": view, "file": filename, "crop_box": bbox,
                        "sha256": sha256(target)})
    manifest = {"schema": "asset-sheet-split-v1", "source": str(source),
                "source_sha256": before, "oriented_size": [width, height],
                "layout": layout, "gutter": gutter, "items": records,
                "unused_cells": list(range(len(object_ids) + 1, 5)) if layout == "quad" else [],
                "view_keys": ["front", side] if layout == "dual" else [],
                "visual_review": "required", "production_ready": False,
                "limits": "Pixel crop only. No identity, orthographic, completeness or scale approval."}
    with (output / "split_manifest.json").open("x", encoding="utf-8") as stream:
        json.dump(manifest, stream, ensure_ascii=False, indent=2)
        stream.write("\n")
    return manifest


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", required=True)
    parser.add_argument("--output-dir", required=True)
    parser.add_argument("--layout", choices=("quad", "dual"), required=True)
    parser.add_argument("--object-id", action="append", required=True)
    parser.add_argument("--side", choices=("left", "right"))
    parser.add_argument("--gutter", type=int, default=0)
    args = parser.parse_args()
    result = split_sheet(args.source, args.output_dir, layout=args.layout,
                         object_ids=args.object_id, side=args.side, gutter=args.gutter)
    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
