#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""audit_reachability.py — 从 SKILL.md 出发做「引用可达性」分析。

解决什么问题:
    本 skill 的文件分两层 —— 外层 `SKILL.md`(+ modules/)与内层的
    assets/、references/ 方法学库。历史事故是:**能力建好了,却没人带路**
    (QC 三道门、22 个文件的导演风格库、Gate↔Step 映射桥,都曾走不到)。
    本脚本把「走不到」变成一条能跑、会说"不"的命令。

判据:
    从 SKILL.md 出发做传递闭包(解析 markdown 链接 + `modules/|references/|assets/` 路径引用),
    凡 `modules/`、`references/`、`assets/` 下的文档类文件**不在闭包内**,即为孤儿。

用法:
    python scripts/audit_reachability.py [技能目录]        # 默认取本脚本的上一级
    python scripts/audit_reachability.py --json

退出码:
    0 = 无孤儿
    1 = 有孤儿(有文件存在但按 SKILL.md 走不到)
"""
from __future__ import annotations

import json
import re
import sys
from collections import defaultdict, deque
from pathlib import Path

DOC_EXT = (".md", ".txt", ".yaml", ".yml", ".json")

MD_LINK_RE = re.compile(r"\]\(\s*([^)\s]+)\s*\)")
BARE_PATH_RE = re.compile(
    r"(?<![\w/])((?:modules|references|assets)/[A-Za-z0-9_./\-]+\.(?:md|txt|yaml|yml|json)(?:\.template)?)"
)
BARE_NAME_RE = re.compile(r"(?<![\w/\-])([A-Za-z0-9_\-]{2,}\.(?:md|txt|yaml|yml|json))(?![\w])")


def iter_docs(skill: Path) -> list[Path]:
    return [
        p for p in skill.rglob("*")
        if p.is_file() and (p.suffix.lower() in DOC_EXT or p.name.endswith(".template"))
    ]


def refs_of(path: Path) -> list[str]:
    try:
        text = path.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return []
    return MD_LINK_RE.findall(text) + BARE_PATH_RE.findall(text) + BARE_NAME_RE.findall(text)


def build_resolver(skill: Path, docs: list[Path]):
    by_name: dict[str, list[Path]] = defaultdict(list)
    for p in docs:
        by_name[p.name].append(p)

    def resolve(ref: str, base: Path) -> Path | None:
        ref = ref.strip().strip("`").split("#")[0]
        if not ref or ref.startswith(("http://", "https://", "mailto:", "#")):
            return None
        cands: list[Path] = []
        if ref.startswith(("modules/", "references/", "assets/")):
            cands.append(skill / ref)
        cands.append(base / ref)
        cands.append(skill / ref)
        for c in cands:
            try:
                cr = c.resolve()
            except OSError:
                continue
            if cr.is_file() and str(cr).startswith(str(skill)):
                return cr
        name = Path(ref).name
        if name in by_name and len(by_name[name]) == 1:
            return by_name[name][0]
        return None

    return resolve


def walk(skill: Path):
    docs = iter_docs(skill)
    resolve = build_resolver(skill, docs)
    entry = skill / "SKILL.md"

    seen: set[Path] = set()
    edges: dict[Path, set[Path]] = defaultdict(set)
    in_deg: dict[Path, set[Path]] = defaultdict(set)
    q: deque[Path] = deque([entry])

    while q:
        cur = q.popleft()
        if cur in seen or not cur.exists():
            continue
        seen.add(cur)
        for r in refs_of(cur):
            tgt = resolve(r, cur.parent)
            if tgt is None:
                continue
            edges[cur].add(tgt)
            in_deg[tgt].add(cur)
            if tgt not in seen:
                q.append(tgt)

    orphans = [p for p in docs if p.resolve() not in seen]
    return docs, seen, edges, in_deg, orphans


def find_orphans(skill: Path) -> list[Path]:
    """给 validate_state.py 复用:返回孤儿文件列表(相对路径已排序)。"""
    _, _, _, _, orphans = walk(skill)
    return sorted(orphans)


def _group(skill: Path, paths: list[Path]) -> dict[str, list[str]]:
    g: dict[str, list[str]] = defaultdict(list)
    for p in paths:
        parts = p.relative_to(skill).parts
        if parts[0] == "modules" or len(parts) < 3:
            key = parts[0]
        else:
            key = f"{parts[0]}/{parts[1]}"
        g[key].append("/".join(parts))
    return g


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    as_json = "--json" in sys.argv
    skill = Path(args[0] if args else Path(__file__).resolve().parents[2]).resolve()

    docs, seen, edges, in_deg, orphans = walk(skill)
    rel = lambda p: str(p.relative_to(skill)).replace("\\", "/")  # noqa: E731

    fragile = []
    for src in seen:
        kids = [t for t in edges.get(src, ()) if len(in_deg[t]) == 1 and t != src]
        if kids and src != skill / "SKILL.md":
            fragile.append((rel(src), sorted(rel(k) for k in kids)))

    if as_json:
        print(json.dumps({
            "skill": str(skill),
            "docs": len(docs),
            "reachable": len(seen),
            "orphans": [rel(p) for p in orphans],
        }, ensure_ascii=False, indent=2))
        return 1 if orphans else 0

    print("== audit_reachability ==")
    print(f"skill: {skill}")
    print(f"文档类文件 {len(docs)}    可达 {len(seen)}    孤儿 {len(orphans)}")
    if orphans:
        print("\n### 孤儿(存在但按 SKILL.md 走不到)")
        for k, v in sorted(_group(skill, orphans).items()):
            print(f"\n  [{k}]  {len(v)} 个")
            for x in sorted(v):
                print(f"      {x}")
    else:
        print("\n### 孤儿:无 ✅")

    if fragile:
        print("\n### 单点入口(入度为 1 —— 那条引用一断就变孤儿)")
        for src, kids in fragile:
            print(f"      {src}  ->  " + ", ".join(kids))

    print(f"\n== 结果: {len(orphans)} 个孤儿 ==")
    if orphans:
        print("→ 有文件建好了却没人带路:在 SKILL.md / 对应 modules 的路由表里补上引用。")
    return 1 if orphans else 0


if __name__ == "__main__":
    raise SystemExit(main())
