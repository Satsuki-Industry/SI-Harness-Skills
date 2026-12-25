"""Prepare canonical filenames for official Tripo CLI from a dual-view receipt.

Local copies only: no HTTP, subprocess, credentials, generation or visual approval.
The generic *_side.png filename is never used to infer the object's side.
"""
from __future__ import annotations

import argparse
import hashlib
from io import BytesIO
import json
from pathlib import Path
import re


def digest(data):
    return hashlib.sha256(data).hexdigest()


def verify_png(data):
    try:
        from PIL import Image
    except ImportError as exc:
        raise RuntimeError("Pillow is required to verify and decode split PNG files") from exc

    # Pillow's verify() stops at IEND without reading its CRC. The split tool
    # always writes a complete, empty IEND chunk at the end of each PNG.
    if not data.endswith(bytes.fromhex("00000000 49454e44 ae426082")):
        raise ValueError("split image lacks a complete PNG end chunk")
    try:
        with Image.open(BytesIO(data), formats=("PNG",)) as image:
            image.verify()
        # verify() checks chunk integrity, not the compressed pixel stream.
        with Image.open(BytesIO(data), formats=("PNG",)) as image:
            image.load()
    except (OSError, SyntaxError, ValueError, Image.DecompressionBombError) as exc:
        raise ValueError("invalid or undecodable split PNG") from exc


def prepare_views(manifest_path, output_dir):
    manifest_path = Path(manifest_path).resolve()
    output = Path(output_dir).resolve()
    if output.exists():
        raise ValueError("output must be a new directory")
    raw = manifest_path.read_bytes()
    manifest = json.loads(raw.decode("utf-8"))
    if (not isinstance(manifest, dict) or manifest.get("schema") != "asset-sheet-split-v1"
            or manifest.get("layout") != "dual"):
        raise ValueError("a dual asset-sheet-split-v1 receipt is required")
    keys = manifest.get("view_keys")
    if keys not in (["front", "left"], ["front", "right"]):
        raise ValueError("explicit front + object left/right view_keys required")
    items = manifest.get("items")
    if not isinstance(items, list) or len(items) != 2 or not all(isinstance(x, dict) for x in items):
        raise ValueError("exactly two view records required")
    ids = [item.get("object_id") for item in items]
    if (not isinstance(ids[0], str) or not re.fullmatch(r"[a-z0-9_]+", ids[0])
            or ids[0] != ids[1] or [item.get("view_key") for item in items] != keys):
        raise ValueError("one stable object_id and matching explicit view records required")
    prepared = []
    previous_source = None
    for item in items:
        filename = item.get("file")
        if not isinstance(filename, str) or not filename:
            raise ValueError("source file required")
        source = (manifest_path.parent / filename).resolve()
        if not source.is_relative_to(manifest_path.parent) or source == manifest_path:
            raise ValueError("source must remain inside the split receipt directory")
        if previous_source is not None and source.samefile(previous_source):
            raise ValueError("front and side must reference distinct source files")
        data = source.read_bytes()
        if digest(data) != item.get("sha256"):
            raise ValueError("split image hash changed")
        verify_png(data)
        previous_source = source
        prepared.append((item, data))
    # All records are validated before any output is created. Copies are byte-identical.
    output.mkdir(parents=True, exist_ok=False)
    records = []
    for item, data in prepared:
        name = item["view_key"] + ".png"
        with (output / name).open("xb") as stream:
            stream.write(data)
        records.append({"view_key": item["view_key"], "file": name,
                        "sha256": digest(data), "source_file": item["file"]})
    result = {"schema": "tripo-cli-views-v1", "object_id": ids[0],
              "source_manifest": {"path": str(manifest_path), "sha256": digest(raw)},
              "view_keys": keys, "inputs": records,
              "production_ready": False, "visual_review": "required",
              "limits": "Distinct source files, filename mapping, byte integrity and PNG decoding only; no generation or visual approval."}
    with (output / "cli_inputs.json").open("x", encoding="utf-8") as stream:
        json.dump(result, stream, ensure_ascii=False, indent=2)
        stream.write("\n")
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--manifest", required=True)
    parser.add_argument("--output-dir", required=True)
    args = parser.parse_args()
    print(json.dumps(prepare_views(args.manifest, args.output_dir), ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
