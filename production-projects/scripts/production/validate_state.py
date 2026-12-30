#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""validate_state.py — 跨管线的「状态一致性」检查器（core 校验器 + 管线 schema）。

用法:
    python -B scripts/production/validate_state.py <项目根目录>  # 自动识别管线 schema
    python -B scripts/production/validate_state.py <项目根目录> --schema product-video
    python -B scripts/production/validate_state.py <项目根目录> --schema 3d-asset
    python -B scripts/production/validate_state.py <项目根目录> --tolerance 3600 --json
    python -B scripts/production/validate_state.py              # 仅执行 skill 自检

退出码:
    0 = 没有 BLOCK(允许有 WARN)
    1 = 有 BLOCK —— 状态文档与产物不一致,续作前须核对;只读复盘保留发现,不改原项目
    2 = 用法错误 / 项目不存在 / schema 不存在或非法

为什么需要这个脚本:
    SKILL.md 要求「每道确认落盘」「pipeline_state 与实际情况一致」,
    但纸面约定拦不住长会话里的规则衰减 —— 历史上出现过
    "产物连续更新 6 天、pipeline_state 一天都没动" 的事故。
    本脚本把「一致性」变成一条能跑、会说"不"的命令。

两层结构(见 project-conventions §6.1):
    core(本文件)  C1..C12 通则；已冻结的旧声明通过独立的兼容投影适配
    schema(scripts/production/schemas/<管线>.json)  state_dir / doc_dirs / required_files /
        stages(关卡编号·名称·圆圈字符·产物) / tolerance_seconds / artifact_globs /
        shot 目录与门记录正则 / 决策 ID 正则 / artifact_placement / deliverable_dirs
        等全部管线差异

检查项:
    C1  skill 自检:SKILL.md / modules 引用的 module、reference、template 是否都存在(引用成链)
    C2  pipeline_state.md 存在,且含「最后更新」
    C3  「最后更新」与产物新旧一致(产物比状态新 → 漂移)
    C4  状态里提到的产物路径真实存在;且不得指向工作区 `_work/`(引用即冻结)
    C5  关卡顺序合法:「未开始」的关卡不得已有产物
    C6  decisions.md 有决策记录,且不早于当前阶段(记忆链未断)
    C7  仅按声明目录和编号线索匹配质检门记录文件，不判断完整镜号、采用版和验收结论
    C8  可达性:没有「存在但 SKILL.md 走不到」的孤儿文件(建好了却没人带路)
    C9  gates.json(如 schema 声明了)结构合法
    C10 目录拓扑:没有未声明的顶层目录;顶层目录名必须匹配命名规范;声明的类别目录不缺失
    C11 产物落位(如 schema 声明了 artifact_placement):同类产物只有一个家
    C12 交付定位(如 schema 声明了 deliverable_dirs): v2 已发布成果在 ../DELIVERABLES/ 内，
        旧布局沿用各自声明；未发布时记录「未产出」。路径可用不代表验收通过。

关于 C10..C12(2026-09-24 新增,原因见 project-conventions §1.6):
    这以前是三个洞 —— 实测事故:相机跟踪项目的 88 个 .blend 散在 6 个目录里,
    交付物声明在工作目录 `09_run/deliver2`(而规范的交付目录 `05_deliver` 不属于任何关卡),
    还声明了一个根本不存在的关卡目录 `06_degenerate_recovery`,校验器却给 0 BLOCK。
    根因不是"模型不守规矩",而是**规约把目录清单的权威交给了 schema,却没有一条检查去读它**。
"""
from __future__ import annotations

import argparse
import fnmatch
from hashlib import sha256
import json
import re
import sys
from datetime import datetime, timedelta
from pathlib import Path

# 别在 skill 目录里留 __pycache__:本文件会 import 同目录的 audit_reachability,
# 默认会写出 scripts/__pycache__/*.pyc —— 那是 skill 目录里的垃圾(实测泄漏过两次)。
# 必须在下面那次 import 之前设。
sys.dont_write_bytecode = True

try:  # 同目录的兄弟脚本;单独分发 validate_state.py 时降级跳过 C8
    from audit_reachability import find_orphans
except ImportError:  # pragma: no cover
    find_orphans = None  # type: ignore[assignment]

STATUS_DONE, STATUS_PARTIAL, STATUS_TODO = "done", "partial", "todo"
MARK_TO_STATUS = {"x": STATUS_DONE, "X": STATUS_DONE, "~": STATUS_PARTIAL, " ": STATUS_TODO}

DEFAULT_TOLERANCE = 3600  # 秒;同轮落盘通常是秒级,超过 1 小时视为漂移
KNOWN_EXT = (".md", ".png", ".jpg", ".jpeg", ".mp4", ".mov", ".json", ".txt", ".blend", ".csv", ".yaml", ".yml")

# 顶层目录命名规范(project-conventions §1.2):两位数字 + `_` + 全大写英文类别
DEFAULT_DIR_NAME_PATTERN = r"^\d{2}_[A-Z][A-Z0-9_]*$"

# 顶层目录里这些不算「未声明」:版本控制与缓存,以及自由区
# (见下面的 _in_free_zone)。注意:`journal/` 与 `tools/` **不在忽略名单里** ——
# 新骨架把它们放在 `00_SPEC/journal/` 与 `03_QC/Tools/`。
DEFAULT_IGNORE_DIRS = {
    "node_modules", "__pycache__",
    ".git", ".svn", ".hg", ".idea", ".vscode", ".venv", ".libtv", ".tools",
}

# 自由区的两种写法(§1.5):
#   ① 下划线**前缀** —— `_work/`、`_raw/`
#   ② `_IP` **后缀** —— `<任务名>_IP/`(IP = In Progress),放该任务的旧版本与过程文件。
#      **后缀是通用规则**:任意层级、任意类别目录下都能用(`02_PROJ/blender/S5_Track_IP/`、
#      `03_QC/Evidence/Track_IP/` …)。2026-09-28 用户明确指示。
DEFAULT_FREE_ZONE_SUFFIXES = ("_IP",)


def _in_free_zone(rel: Path, suffixes: tuple[str, ...] = DEFAULT_FREE_ZONE_SUFFIXES) -> bool:
    """路径是否落在**自由区**里(§1.5):任意层级出现

      ① `_` 开头的目录段(`_work/`、`_raw/`),或
      ② `_IP` 结尾的目录段(`S5_Track_IP/`)

    即算。此类目录不参与新鲜度、产物落位检查；豁免不构成删除授权。
    """
    for part in rel.parts[:-1]:
        if part.startswith("_"):
            return True
        if suffixes and part.endswith(suffixes):
            return True
    return False

SCHEMA_DIR = Path(__file__).resolve().parent / "schemas"

# 引用路径的「尾巴」:旧版行为,排除空白与中英标点
PATH_TAIL = r"[^\s`'\"（）()【】,，。;；、|]+"
# 开启花括号列举展开时,允许把 `{a, b, c}` 整体吃进来(故第一分支必须排除花括号)
PATH_TAIL_BRACE = r"(?:[^\s`'\"（）(){}【】,，。;；、|]|\{[^{}]*\})+"
BRACE_GROUP_RE = re.compile(r"\{([^{}]*)\}")


class SchemaError(Exception):
    """schema 文件缺失 / 必填字段非法。"""


# ------------------------------------------------------------ 管线 schema
def derive_dir_prefix_pattern(doc_dirs: list[str]) -> str:
    """由 doc_dirs 的键推导「编号正则」。

    旧版把 `\\d{2}_` 写死在代码里。这里从目录清单反推:所有目录都是
    「若干位数字 + 同一个分隔符」时,得到 `\\d{N}<sep>`;否则退化为目录名的字面枚举。
    """
    if doc_dirs:
        hits = [re.match(r"^(\d+)([^0-9])", d) for d in doc_dirs]
        if all(hits):
            digits = {h.group(1) for h in hits if h}          # type: ignore[union-attr]
            seps = {h.group(2) for h in hits if h}            # type: ignore[union-attr]
            widths = {len(d) for d in digits}
            if len(widths) == 1 and len(seps) == 1:
                return rf"\d{{{next(iter(widths))}}}{re.escape(next(iter(seps)))}"
    if not doc_dirs:
        return r"\d{2}_"
    alts = sorted((re.escape(d) for d in doc_dirs), key=len, reverse=True)
    return "|".join(alts)


def build_path_re(prefix: str, braces: bool) -> re.Pattern[str]:
    tail = PATH_TAIL_BRACE if braces else PATH_TAIL
    return re.compile(r"(?<![\w/])((?:" + prefix + r")" + tail + r")")


def expand_ref(raw: str, limit: int = 64) -> list[str]:
    """把 `02_src/{a, b, c}/` 展开成多条引用;无花括号时原样返回。"""
    out: list[str] = []
    stack = [raw]
    while stack:
        s = stack.pop()
        m = BRACE_GROUP_RE.search(s)
        if m is None or len(out) + len(stack) >= limit:
            out.append(s)
            continue
        for alt in m.group(1).split(","):
            alt = alt.strip()
            if alt:
                stack.append(s[: m.start()] + alt + s[m.end():])
    return out


class Stage:
    """一个关卡:编号 + 名称 + 圆圈字符 + 该关的产物路径(相对项目根)。"""

    __slots__ = ("num", "name", "circled", "artifacts")

    def __init__(self, raw: dict, where: str) -> None:
        try:
            self.num = int(raw["n"])
            self.name = str(raw["name"])
            self.circled = str(raw["circled"])
        except (KeyError, TypeError, ValueError) as exc:
            raise SchemaError(f"{where}: stage 缺少合法的 n/name/circled({exc!r})") from exc
        self.artifacts = [str(x) for x in raw.get("artifacts") or []]


class Schema:
    """一条管线的差异声明。core 只通过它接触管线细节。"""

    def __init__(self, name: str, data: dict, path: Path) -> None:
        self.name = name
        self.path = path
        self.display_name = str(data.get("display_name") or name)
        self.aliases = [str(a) for a in data.get("aliases") or []]

        for key in ("state_dir", "doc_dirs"):
            if not data.get(key):
                raise SchemaError(f"{path.name}: 缺少必填字段 {key}")

        self.state_dir = str(data["state_dir"])
        self.state_file = str(data.get("state_file") or "pipeline_state.md")
        self.decisions_file = str(data.get("decisions_file") or "decisions.md")
        self.state_rel = f"{self.state_dir}/{self.state_file}"
        self.decisions_rel = f"{self.state_dir}/{self.decisions_file}"

        self.tolerance = int(data.get("tolerance_seconds", DEFAULT_TOLERANCE))
        self.doc_dirs = [str(d) for d in data["doc_dirs"]]
        self.required_files = [str(f) for f in data.get("required_files") or []]
        self.required_severity = str(data.get("required_files_severity") or "warn")
        self.artifact_globs = [str(g) for g in data.get("artifact_globs") or ["**/*"]]
        self.exclude_dirs = {str(d) for d in data.get("artifact_exclude_dirs") or [self.state_dir]}
        self.exclude_globs = [str(g) for g in data.get("artifact_exclude_globs") or []]
        self.extensions = tuple(str(e) for e in data.get("artifact_extensions") or KNOWN_EXT)

        self.gates_json = data.get("gates_json") or None
        self.qc = data.get("qc") or None
        self.path_ref = data.get("path_ref") or {}

        # --- 产物拓扑(project-conventions §1.4–§1.6)-----------------------------
        # doc_dirs 是【目标拓扑白名单】,不是磁盘现状的抄本;抄现状 = 把违规洗成合规(§1.6)。
        self.aux_dirs = [str(d) for d in data.get("aux_dirs") or []]
        self.ignore_dirs = {str(d) for d in data.get("ignore_dirs") or []} | DEFAULT_IGNORE_DIRS
        # 扩展名 → 允许出现的顶层目录。只声明管线在意的重产物;没声明的扩展名不检查。
        self.artifact_placement = {
            str(ext): [str(d).strip("/") for d in dirs]
            for ext, dirs in (data.get("artifact_placement") or {}).items()
        }
        self.placement_severity = str(data.get("placement_severity") or "warn")
        self.dir_topology_severity = str(data.get("dir_topology_severity") or "warn")
        # v1.3:编号不再是"关卡顺序"而是"类别代号",所以 C10b 从
        # 「编号目录必须对应关卡」改为「顶层目录名必须匹配命名规范」。
        self.dir_name_pattern = str(data.get("dir_name_pattern") or DEFAULT_DIR_NAME_PATTERN)
        self.dir_name_re = re.compile(self.dir_name_pattern)
        self.dir_name_severity = str(
            data.get("dir_name_severity") or data.get("unmapped_dir_severity") or "warn"
        )
        self.unmapped_dir_severity = self.dir_name_severity  # 兼容旧字段名
        # 自由区的后缀写法(§1.5):`<任务名>_IP/`。默认全局生效,可按管线覆盖。
        self.free_zone_suffixes = tuple(
            data.get("free_zone_suffixes") or DEFAULT_FREE_ZONE_SUFFIXES
        )
        # 交付物的家(C12):**按类型分家**,所以是列表 ——
        # blend 类交付在 `02_PROJ/blender/`,视频/序列帧类交付在 `05_OPS/`(用户 2026-09-28 明确)。
        # 兼容旧的单数字段 `deliverable_dir`;不声明则整条检查跳过,老管线不受影响。
        _dd = data.get("deliverable_dirs")
        if _dd is None and data.get("deliverable_dir"):
            _dd = [data["deliverable_dir"]]
        self.deliverable_dirs = [str(d).strip("/") for d in _dd] if _dd else None
        self.deliverable_label = str(data.get("deliverable_label") or "最终交付物")
        self.work_dirs = [str(d).strip("/") for d in data.get("work_dirs") or ["_work"]]
        self.work_ref_severity = str(data.get("work_ref_severity") or "warn")

        self.decision_re = re.compile(str(data.get("decision_id_pattern") or r"\bD-\d{2,}\b"))
        self.decision_hint = str(data.get("decision_id_hint") or "D-00N")

        self.stages = [Stage(s, path.name) for s in data.get("stages") or []]
        nums = [s.num for s in self.stages]
        if len(set(nums)) != len(nums):
            raise SchemaError(f"{path.name}: stages 的编号 n 有重复")
        self.stages_by_num = {s.num: s for s in self.stages}
        self.circled = {s.num: s.circled for s in self.stages}
        self.stage_example = (
            f"- [ ] {self.stages[0].circled} {self.stages[0].name}" if self.stages else "- [ ] ① <关卡名>"
        )
        self.gate_line_re = (
            re.compile(r"^\s*[-*]\s*\[([xX~ ])\]\s*(" + "|".join(re.escape(s.circled) for s in self.stages) + r")")
            if self.stages
            else None
        )

        # 编号正则:显式声明优先,否则由 doc_dirs 推导(旧版这里写死 \d{2}_)
        self.dir_number_pattern = str(data.get("dir_prefix_pattern") or derive_dir_prefix_pattern(self.doc_dirs))
        self.expand_braces = bool(self.path_ref.get("brace_lists"))
        self.path_re = build_path_re(self.dir_number_pattern, braces=False)
        self.path_brace_re = build_path_re(self.dir_number_pattern, braces=True)

    @property
    def stage_artifact_dirs(self) -> set[str]:
        """关卡声明覆盖到的顶层目录(含 state_dir 与 qc.dir)。C10 的白名单右半边。"""
        out: set[str] = {self.state_dir}
        for s in self.stages:
            for a in s.artifacts:
                seg = a.replace("\\", "/").split("/")[0].strip()
                if seg:
                    out.add(seg)
        if self.qc and self.qc.get("dir"):
            out.add(str(self.qc["dir"]).replace("\\", "/").split("/")[0].strip())
        return {d for d in out if d}

    @property
    def numbered_doc_dirs(self) -> list[str]:
        """doc_dirs 里「两位数字 + 分隔符」形式的编号目录 —— 它们必须各自对应一个关卡。"""
        return [d for d in self.doc_dirs if re.match(r"^\d+[^0-9]", d)]


def load_schemas() -> dict[str, Schema]:
    out: dict[str, Schema] = {}
    if not SCHEMA_DIR.is_dir():
        return out
    for path in sorted(SCHEMA_DIR.glob("*.json")):
        data = json.loads(read_text(path))
        if not isinstance(data, dict):
            raise SchemaError(f"{path.name}: 顶层必须是 JSON 对象")
        out[path.stem] = Schema(path.stem, data, path)
    return out


class Report:
    def __init__(self) -> None:
        self.blocks: list[str] = []
        self.warns: list[str] = []
        self.passes: list[str] = []

    def block(self, msg: str) -> None:
        self.blocks.append(msg)

    def warn(self, msg: str) -> None:
        self.warns.append(msg)

    def ok(self, msg: str) -> None:
        self.passes.append(msg)


def read_text(path: Path) -> str:
    for enc in ("utf-8-sig", "gbk", "cp936"):
        try:
            return path.read_text(encoding=enc)
        except (UnicodeDecodeError, LookupError):
            continue
    return path.read_text(encoding="utf-8", errors="replace")


# ---------------------------------------------------------------- C1 skill 自检
REF_RE = re.compile(
    r"(?<![\w/])((?:modules|references|assets)/[A-Za-z0-9_./\-]+\.(?:md|txt|yaml|json)(?:\.template)?)(?![A-Za-z0-9_.\-])"
)


def check_skill_refs(skill_dir: Path, rep: Report) -> None:
    skill_md = skill_dir / "SKILL.md"
    if not skill_md.exists():
        rep.block(f"skill 自检:找不到 {skill_md}")
        return
    scanned = 0
    missing: list[str] = []
    for src in [skill_md, *sorted((skill_dir / "modules").glob("*.md"))]:
        if not src.exists():
            continue
        for ref in set(REF_RE.findall(read_text(src))):
            scanned += 1
            if not (skill_dir / ref).exists():
                missing.append(f"{src.name} -> {ref}")
    if missing:
        rep.block(f"skill 自检:有 {len(missing)} 个引用指向不存在的文件 —— " + "; ".join(missing[:6]))
    else:
        rep.ok(f"skill 自检:引用成链({scanned} 条引用全部存在)")


# ------------------------------------------------------------- C8 可达性/孤儿
def check_orphans(skill_dir: Path, rep: Report) -> None:
    """没有「文件存在、但按 SKILL.md 指路走不到」的孤儿。

    历史事故:QC 三道门与 22 个文件的导演风格库都曾建好却没人带路。
    """
    if find_orphans is None:
        return
    try:
        orphans = find_orphans(skill_dir)
    except Exception as exc:  # noqa: BLE001
        rep.warn(f"可达性审查执行失败:{exc}")
        return
    if orphans:
        names = ", ".join(str(p.relative_to(skill_dir)).replace("\\", "/") for p in orphans[:8])
        more = " …" if len(orphans) > 8 else ""
        rep.warn(
            f"存在 {len(orphans)} 个孤儿文件(建好了但 SKILL.md 走不到):{names}{more}"
            "。跑 scripts/audit_reachability.py 看全量,并在 SKILL.md / modules 路由表里补引用"
        )
    else:
        rep.ok("可达性:无孤儿文件")


# ------------------------------------------------------------ C2/C3 落盘与漂移
LAST_UPDATE_RE = re.compile(r"最后更新\s*[:：]\s*(\d{4})-(\d{2})-(\d{2})[ T](\d{1,2}):(\d{2})")


def parse_last_update(text: str) -> datetime | None:
    m = LAST_UPDATE_RE.search(text)
    if not m:
        return None
    y, mo, d, h, mi = (int(x) for x in m.groups())
    try:
        return datetime(y, mo, d, h, mi)
    except ValueError:
        return None


_WORKSPACE_SCOPE = None


def _workspace_scope():
    global _WORKSPACE_SCOPE
    if _WORKSPACE_SCOPE is None:
        import importlib.util
        spec = importlib.util.spec_from_file_location('production_workspace_scope', Path(__file__).with_name('workspace_scope.py'))
        if spec is None or spec.loader is None:
            raise ValueError('workspace scope helper unavailable')
        _WORKSPACE_SCOPE = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(_WORKSPACE_SCOPE)
    return _WORKSPACE_SCOPE


def iter_artifacts(root: Path, schema: Schema):
    """产出物。

    纳入:`artifact_globs`;排除:隐藏顶层目录、`_` 开头的自由区(`_work/` 工作区、`_raw/` 协作区),
    `artifact_exclude_dirs`、`artifact_exclude_globs`(按 glob 匹配相对路径 —— 管线自身的源码树 /
    skill 目录应在 schema 里声明排除,否则改一次源码就会误报「产物比状态新」)。

    为什么排除 `_` 开头的目录:`_work/` 是工作区,按 §1.4 它**任何时刻都可以被清理**,
    拿它当"产物"去和状态文档比新旧,只会逼着人把状态时间戳假装刷新。
    """
    scope = _workspace_scope()
    root = scope.audit_root(root)
    seen: set[Path] = set()
    files = tuple(scope.walk_files(root))
    for pattern in schema.artifact_globs:
        for p in files:
            if not scope.glob_match(p.relative_to(root).as_posix(), pattern):
                continue
            rel = p.relative_to(root)
            if not rel.parts or rel.parts[0].startswith(".") or rel.parts[0] in schema.exclude_dirs:
                continue
            if _in_free_zone(rel, schema.free_zone_suffixes):
                continue
            relposix = rel.as_posix()
            if any(fnmatch.fnmatch(relposix, g) for g in schema.exclude_globs):
                continue
            if rel in seen:
                continue
            seen.add(rel)
            yield p, rel


def newest_artifact(root: Path, schema: Schema, *, collect=None) -> tuple[Path, float] | None:
    best: tuple[Path, float] | None = None
    for p, rel in iter_artifacts(root, schema):
        m = p.stat().st_mtime
        if collect is not None:
            collect[rel.as_posix()] = m
        if best is None or m > best[1]:
            best = (p, m)
    return best


def fmt(ts: float) -> str:
    return datetime.fromtimestamp(ts).strftime("%Y-%m-%d %H:%M")


def unique_evidence(pairs):
    result = dict(pairs)
    if len(result) != len(pairs):
        raise ValueError('迁移证据重复键')
    return result


def check_relocation(root, schema, refs, gate_refs, artifacts, tol, relocation, rep):
    pin, adopted = relocation
    state_mtime = (root / schema.state_rel).stat().st_mtime

    scope = _workspace_scope()
    container = scope.layout_roots(root)['container']
    prefix = root.relative_to(container)

    def relative(name):
        return name[3:] if name.startswith('../') else (prefix / name).as_posix()

    required = {relative(name) for name in [*schema.required_files, *refs]}
    if schema.gates_json:
        required.add(relative(schema.gates_json.get('file') or f'{schema.state_dir}/gates.json'))
    for name, ts in artifacts.items():
        if ts - state_mtime > tol:
            required.add(relative(name))
            rep.warn(f'迁移时间异常: `{name}` 比状态文档新 {timedelta(seconds=int(ts-state_mtime))}')
    outputs = {relative(name) for name in artifacts}
    rep.warn('迁移复核只对账交出范围，不授予复工、发布或覆盖权限')
    if adopted not in outputs or adopted not in {relative(name) for name in refs}:
        rep.block('迁移采用版未确认或未绑定状态引用，须核对原决定')
        return
    try:
        if sys.stdin.isatty():
            raise ValueError('须从标准输入提供交出快照')
        raw = sys.stdin.buffer.read(144_001)
        if not raw or len(raw) > 144_000 or sha256(adopted.encode('utf-8') + b'\0' + raw).hexdigest() != pin:
            raise ValueError('缺少交出依据、过大或采用路径与快照的独立摘要不符')
        proof = json.loads(raw, object_pairs_hook=unique_evidence)
        if not isinstance(proof, dict) or set(proof) != {'root', 'files'} or not isinstance(proof['files'], dict):
            raise ValueError('需要交出时的文件快照，不能用开工回执')
        origin, files = proof['root'], proof['files']
        if not isinstance(origin, str) or not re.fullmatch('[0-9a-f]{64}', origin) or origin in {
                sha256(str(p).encode()).hexdigest() for p in (root, container)}:
            raise ValueError('缺少独立交出根或使用了目标自身')
        if missing := required - files.keys():
            raise ValueError('缺交出依据: ' + '; '.join(sorted(missing)))
        if files.keys() - (required | outputs):
            raise ValueError('交出依据含检查范围外路径，须分开核实')
        for name in sorted(gate_refs):
            if name not in refs and name not in artifacts:
                raise ValueError('门证据不在可核范围，未核实: ' + name)
            if relative(name) not in files:
                raise ValueError('门证据未核实: ' + name)
        for name, expected in files.items():
            path = container / name
            if (not isinstance(expected, str) or not re.fullmatch('[0-9a-f]{64}', expected)
                    or not name or ':' in name or '\\' in name or path.as_posix() != container.as_posix().rstrip('/') + '/' + name
                    or not scope.is_owned(container, path) or not path.is_file() or path.stat().st_nlink != 1):
                raise ValueError('无法核实迁移文件: ' + name)
            digest = sha256()
            with path.open('rb') as stream:
                for chunk in iter(lambda: stream.read(1024 * 1024), b''):
                    digest.update(chunk)
            if digest.hexdigest() != expected:
                raise ValueError(f'版本冲突: {name} 交出 {expected}，目标 {digest.hexdigest()}')
    except (OSError, ValueError, RecursionError) as exc:
        rep.block(f'迁移对账未通过: {exc}')
        return
    rep.ok(f'迁移对账一致: 交出根 {origin}，交出摘要 {pin}，采用 {adopted}，已核 {len(files)} 项')


def check_state_freshness(root: Path, state: Path, text: str, tol: int, schema: Schema, rep: Report,
                          artifacts: dict[str, float] | None = None) -> datetime | None:
    stated = parse_last_update(text)
    if stated is None:
        rep.block(f"{schema.state_file} 没有「最后更新」时间戳 —— 按规则这等于没落盘(补上 YYYY-MM-DD HH:MM)")
    else:
        rep.ok(f"「最后更新」= {stated:%Y-%m-%d %H:%M}")

    newest = newest_artifact(root, schema, collect=artifacts)
    if newest is not None:
        npath, nmtime = newest
        rel = npath.relative_to(root)
        if artifacts is None:
            state_mtime = state.stat().st_mtime
            gap = nmtime - state_mtime
            if gap > tol:
                rep.block(
                    f"产物比状态文档新 {timedelta(seconds=int(gap))}:最新产物 `{rel}`({fmt(nmtime)}),"
                    f"而 {schema.state_file} 最后修改是 {fmt(state_mtime)} —— 这段时间的落盘漏了"
                )
            else:
                rep.ok(f"状态与最新产物同步(最新产物 `{rel}` {fmt(nmtime)})")

        if stated is not None:
            sg = nmtime - stated.timestamp()
            if sg > tol:
                rep.warn(
                    f"「最后更新」({stated:%Y-%m-%d %H:%M})比最新产物(`{rel}` {fmt(nmtime)})旧 "
                    f"{timedelta(seconds=int(sg))} —— " + ('迁移时间差须单独核对' if artifacts is not None else '时间戳本身也过期了')
                )
    return stated


# ------------------------------------------------------------ C4 引用的产物存在
def check_referenced_paths(root: Path, text: str, schema: Schema, rep: Report) -> set[str]:
    ref_re = schema.path_brace_re if schema.expand_braces else schema.path_re
    refs: set[str] = set()
    for raw in ref_re.findall(text):
        for piece in (expand_ref(raw) if schema.expand_braces else [raw]):
            p = piece.rstrip(":：/\\")
            if "/" in p or p.endswith(schema.extensions):
                refs.add(p)
    scope = _workspace_scope()
    root = scope.audit_root(root)
    outside = sorted(reference for reference in refs if (root / reference).exists() and not scope.is_owned(root, root / reference))
    if outside:
        rep.block('Agent产物引用越界或经过链接，不能按受管产物通过: ' + '; '.join(outside[:6]))
    if scope.layout_roots(root)['kind'] == 'ascii-shared':
        tail = PATH_TAIL_BRACE if schema.expand_braces else PATH_TAIL
        names = 'ASSETS|DOCS|DELIVERABLES' if scope.layout_roots(root)['version'] >= 2 else 'ASSETS'
        for raw in re.findall(r'(?<![\w/])\.\./(?:' + names + r')/' + tail, text):
            for item in (expand_ref(raw) if schema.expand_braces else [raw]):
                reference = item.rstrip(':：/\\')
                if not scope.is_shared_reference(root, root / reference):
                    rep.block('共享输入引用未确认位于真实共享目录: ' + reference)
                refs.add(reference)
    missing = sorted(r for r in refs if not (root / r).exists())
    if missing:
        rep.block(f"状态文档引用了 {len(missing)} 个不存在的产物路径 —— " + "; ".join(f"`{m}`" for m in missing[:6]))
    elif refs:
        rep.ok(f"状态引用的 {len(refs)} 个产物路径都存在")

    # C4b 「引用即冻结」(§1.4 规则 3 / §3.4):工作目录需保护；正式证据不得引用未冻结副本，目录名不授予清理权。
    #   自由区 = 任意层级出现 ① `_` 开头的目录段(顶层 `_work/`、`_raw/`),或
    #            ② `_IP` 结尾的目录段(`<任务名>_IP/`)。
    workrefs: set[str] = set()
    patterns = [r"(?:[A-Za-z0-9_.\-]+/)*_[A-Za-z0-9_.\-]+/" + PATH_TAIL]
    patterns += [re.escape(w) + r"/" + PATH_TAIL for w in schema.work_dirs if w]
    for pat in patterns:
        for raw in re.findall(r"(?<![\w/])(" + pat + r")", text):
            p = raw.rstrip(":：/\\")
            if "/" in p or p.endswith(schema.extensions):
                workrefs.add(p)
    if workrefs:
        msg = (
            "状态文档引用了自由区文件:" + "; ".join(f"`{r}`" for r in sorted(workrefs)[:5])
            + " —— 工作目录(`_work/`、`<任务名>_IP/`)须明确冻结和依赖保护，目录名不授予清理许可(§1.4):"
              "请核对是受保护工作依赖还是正式验收证据；后者须冻结／升格并更新引用，依赖保留不自动认证门通过"
        )
        if schema.work_ref_severity == "block":
            rep.block(msg)
        else:
            rep.warn(msg)
    return refs


# ------------------------------------------------------- C5 关卡顺序 / 未确认越关
def parse_gates(text: str, schema: Schema) -> dict[int, str]:
    if schema.gate_line_re is None:
        return {}
    rev = {v: k for k, v in schema.circled.items()}
    out: dict[int, str] = {}
    for line in text.splitlines():
        m = schema.gate_line_re.match(line)
        if not m:
            continue
        mark, circled = m.groups()
        num = rev.get(circled)
        if num is not None:
            status = MARK_TO_STATUS[mark]
            if num in out:
                issue = '重复且状态冲突' if out[num] != status else '重复'
                raise ValueError(f'关卡清单中 {circled} {issue}，不能据此选择当前进度')
            out[num] = status
    return out


def count_artifacts(root: Path, relpaths: list[str]) -> tuple[int, list[str]]:
    """数一关声明的产物。

    v1.3 起支持 **glob**(`*` `?` `[`)—— 因为六块骨架里一个目录会被多关共用
    (product-video 的 ②④⑤ 关产物都在 `01_DOC/`),靠目录名已经分不开关卡,
    必须让每关声明自己的文件模式,例如 `01_DOC/*_分镜脚本_V*.md`。
    """
    scope = _workspace_scope()
    root = scope.audit_root(root)
    total, hits = 0, []
    files = tuple(scope.walk_files(root))
    for rel in relpaths:
        if any(ch in rel for ch in "*?["):
            n = sum(1 for f in files if scope.glob_match(f.relative_to(root).as_posix(), rel))
            if n:
                total += n
                hits.append(f"{rel}({n})")
            continue
        p = root / rel
        if not scope.is_owned(root, p):
            continue
        if p.is_file():
            total += 1
            hits.append(rel)
        elif p.is_dir():
            n = sum(1 for f in scope.walk_files(root, p))
            if n:
                total += n
                hits.append(f"{rel}({n})")
    return total, hits


def _asset_stage_projection(root: Path, text: str, schema: Schema, gates: dict[int, str],
                            rep: Report, delivery: str | None) -> tuple[dict[int, tuple[int, list[str], str]], set[int]]:
    """Adapt frozen 3D declarations without rewriting schema, stage names or checkboxes."""
    counts = {}
    not_applicable = set()
    if 2 in gates:
        # The old generic evidence parent also holds geometry, lighting and review files.
        paths = [p for p in schema.stages_by_num[2].artifacts if p != '03_QC/Evidence']
        paths.extend(['03_QC/Evidence/images', '03_QC/Evidence/image'])
        n, hits = count_artifacts(root, paths)
        counts[2] = (n, hits, ', '.join(paths))
        note = re.search(r'(?m)^[ \t]*(?:[-*][ \t]+)?(?:各阶段已做事项与不适用项[:：][ \t]*)?'
                         r'②[ \t]*不适用[ \t]*[:：][ \t]*\S', text)
        if note:
            if gates[2] != STATUS_TODO:
                rep.block('② 已登记进行中或已完成，不得同时声明整阶段不适用；请按对象核实范围')
            elif not n:
                # Exempt only from the gap warning. The artifact conflict still takes precedence.
                not_applicable.add(2)
    if 4 in gates:
        # C12 remains the sole path verifier; a missing or invalid reference is not evidence.
        # In v2, work renders in 05_OPS cannot start or complete publication.
        selected = delivery if delivery is not None else check_deliverable(root, text, schema, Report())
        if getattr(schema, 'shared_project_delivery', False):
            counts[4] = (int(bool(selected)), [selected] if selected else [], '未发布或缺少有效的 ../DELIVERABLES/ 定位')
        elif gates[4] == STATUS_DONE and selected:
            target = root / selected
            if target.is_file() or next(_workspace_scope().walk_files(target), None) is not None:
                counts[4] = (1, [selected], selected)
    return counts, not_applicable


def check_gate_order(root: Path, text: str, schema: Schema, rep: Report, *, delivery: str | None = None) -> None:
    previous_blocks = len(rep.blocks)
    try:
        gates = parse_gates(text, schema)
    except ValueError as exc:
        rep.block(str(exc))
        return
    # Old brief records may have no checklist at all. A partially filled or
    # explicitly empty checklist, on the other hand, cannot establish order.
    if not gates and not re.search(r'(?m)^[ \t]*(?:#+[ \t]+)?(?:已完成关卡|阶段)[ \t]*[:：]?[ \t]*$', text):
        rep.warn(f"状态文档里没找到形如 `{schema.stage_example}` 的关卡清单,跳过关卡顺序检查")
        return
    missing = [stage.circled for stage in schema.stages if stage.num not in gates]
    if missing:
        rep.block('关卡清单缺少有效记录：' + '、'.join(missing))

    counts, not_applicable = {}, set()
    if schema.name == '3d-asset':
        root = _workspace_scope().audit_root(root)
        schema = schema_for_scope(root, schema)
        counts, not_applicable = _asset_stage_projection(root, text, schema, gates, rep, delivery)
    todo_but_has_output = []
    for num, status in sorted(gates.items()):
        stage = schema.stages_by_num.get(num)
        if stage is None:
            continue
        # 故意声明空产物的关卡(如「交付」在能力验证管线里是"交付记录",不新造产物):
        # schema 已在 artifacts_note 里写明理由,这类关卡不参与产物一致性判定。
        if not stage.artifacts:
            continue
        if num in counts:
            n, hits, expectation = counts[num]
        else:
            n, hits = count_artifacts(root, stage.artifacts)
            expectation = ', '.join(stage.artifacts)
        if status == STATUS_TODO and n > 0:
            todo_but_has_output.append(
                f"{stage.circled} {stage.name} 标记为「未开始」,但 " + "、".join(hits) + f" 已有 {n} 个文件"
            )
        elif status == STATUS_DONE and n == 0:
            rep.warn(f"{stage.circled} {stage.name} 标记为「已完成」,但找不到对应产物({expectation})")

    if todo_but_has_output:
        for msg in todo_but_has_output:
            rep.block(msg)
    elif len(rep.blocks) == previous_blocks:
        rep.ok("关卡顺序合法:「未开始」的关卡没有产物")

    started = [n for n, s in gates.items() if s != STATUS_TODO]
    if not started:
        return
    skipped = [n for n in range(min(started), max(started) + 1)
               if gates.get(n) == STATUS_TODO and n not in not_applicable]
    if skipped:
        rep.warn("存在「中间关卡未开始、后面关卡却在推进」:" + "、".join(schema.circled.get(n, str(n)) for n in skipped))


# ------------------------------------------------------------- C6 决策记忆链
DATE_RE = re.compile(r"(\d{4})-(\d{2})-(\d{2})")


def check_decisions(root: Path, stated: datetime | None, schema: Schema, rep: Report) -> None:
    f = root / schema.state_dir / schema.decisions_file
    if not f.exists():
        rep.warn(f"缺少 {schema.decisions_rel}(决策记忆链)")
        return
    if not _workspace_scope().is_owned(root, f):
        rep.block('Agent决策记录位于受管范围之外，未读取其内容')
        return
    text = read_text(f)
    ids = set(schema.decision_re.findall(text))
    dates = []
    for y, mo, d in DATE_RE.findall(text):
        try:
            dates.append(datetime(int(y), int(mo), int(d)))
        except ValueError:
            continue
    name = schema.decisions_file
    if not ids:
        rep.warn(f"{name} 里没有 `{schema.decision_hint}` 形式的决策 ID")
    elif not dates:
        rep.warn(f"{name} 有 {len(ids)} 条决策但没有日期(无法判断是否断更)")
    else:
        latest = max(dates)
        rep.ok(f"{name}:{len(ids)} 条决策,最新日期 {latest:%Y-%m-%d}")
        if stated is not None and latest.date() < stated.date():
            rep.warn(
                f"{name} 最新日期({latest:%Y-%m-%d})早于状态最后更新({stated:%Y-%m-%d})—— "
                "这段期间的决策可能没记(记忆链断更)"
            )


# --------------------------------------------------- C7 质检门记录覆盖率
def _shot_in_name(shot: str, name: str) -> bool:
    """shot 形如 's5';按词边界匹配,避免 s1 命中 s10。"""
    return re.search(rf"(?<![0-9a-z]){re.escape(shot)}(?![0-9])", name, re.IGNORECASE) is not None


def collect_track_shots(root: Path, track: dict) -> set[str]:
    """按 schema 声明的 shot 目录/正则收集镜号;kind=dir 看子目录,kind=file 看文件名。"""
    scope = _workspace_scope()
    root = scope.audit_root(root)
    shots: set[str] = set()
    base = root / str(track.get("dir") or "")
    if not scope.is_owned(root, base) or not base.is_dir():
        return shots
    if str(track.get("kind") or "file") == "dir":
        pat = re.compile(str(track.get("dir_pattern") or r"^s0*(\d+)"), re.IGNORECASE)
        for d in base.iterdir():
            if not scope.is_owned(root, d) or not d.is_dir():
                continue
            if not any(scope.walk_files(root, d)):
                continue
            m = pat.match(d.name)
            shots.add(f"s{int(m.group(1))}" if m and m.groups() else d.name.lower())
    else:
        pat = re.compile(str(track.get("file_pattern") or r"^s0*(\d+)"), re.IGNORECASE)
        for f in scope.walk_files(root, base):
            m = pat.match(f.name)
            if m and m.groups():
                shots.add(f"s{int(m.group(1))}")
    return shots


def check_gate_records(root: Path, schema: Schema, rep: Report) -> None:
    qc = schema.qc
    if not qc:
        return
    qc_rel = str(qc.get("dir") or "")
    if not qc_rel:
        return
    scope = _workspace_scope()
    root = scope.audit_root(root)
    qc_dir = root / qc_rel
    if not scope.is_owned(root, qc_dir):
        return
    tracks = [t for t in qc.get("tracks") or []]

    state: list[tuple[dict, set[str], list[str]]] = []
    gate_files: list[Path] = []
    for track in tracks:
        gates = sorted(f for f in scope.walk_files(root, qc_dir) if scope.glob_match(f.relative_to(qc_dir).as_posix(), str(track.get("gate_glob") or "*"))) if qc_dir.is_dir() else []
        shots = collect_track_shots(root, track)
        missing = sorted(s for s in shots if not any(_shot_in_name(s, f.name) for f in gates))
        state.append((track, shots, missing))
        gate_files.extend(gates)

    total_missing = 0
    for track, _shots, missing in state:
        if missing:
            total_missing += len(missing)
            rep.warn(
                "仅按声明目录与编号匹配，未核采用版，须对照实际交付复核。"
                f"{track.get('missing_prefix') or '门记录缺失'}:{', '.join(missing)} 已有{track.get('kind_label') or '产物'},"
                f"但 {qc_rel}/ 里没有 {track.get('gate_glob_hint') or track.get('gate_glob') or ''}(见 SKILL.md「质检门」)"
            )

    # 即使没声明 track(如能力验证管线),QC 目录里只要有门记录,就必须有分数标尺。
    if qc_dir.is_dir():
        for g in sorted(f for f in scope.walk_files(root, qc_dir) if scope.glob_match(f.relative_to(qc_dir).as_posix(), 'gate_*.md')):
            if g not in gate_files:
                gate_files.append(g)

    scorecard = qc.get("scorecard_file")
    if gate_files and scorecard and not (qc_dir / str(scorecard)).exists():
        rep.warn(f"有门记录但没有 {qc_rel}/{scorecard}(分数标尺未汇总,无法跨镜/跨版本比较)")

    if total_missing == 0 and any(shots for _t, shots, _m in state):
        detail = " / ".join(f"{t.get('ok_label') or t.get('label') or ''} {len(s)} 个编号" for t, s, _m in state)
        rep.ok(f"质检门记录文件匹配（仅声明目录内的编号，未核采用版、完整镜号和验收结论）: {detail}")


# --------------------------------------------------------------- C9 gates.json
GATE_STATUSES = ("pending", "passed", "failed")


def check_gates_json(root: Path, schema: Schema, rep: Report, *, relocating=False) -> set[str] | None:
    """gates.json(project-conventions §3.3)结构合法。文件缺失时的行为由 schema 决定。"""
    cfg = schema.gates_json
    if not cfg:
        return
    rel = str(cfg.get("file") or f"{schema.state_dir}/gates.json")
    path = root / rel
    if not path.exists():
        missing = str(cfg.get("missing") or "skip")
        if missing == "block":
            rep.block(f"缺少 {rel} —— 门禁结构化状态未落盘(见 project-conventions §3.3)")
        elif missing == "warn":
            rep.warn(f"缺少 {rel} —— 门禁结构化状态未落盘(见 project-conventions §3.3)")
        return

    if not _workspace_scope().is_owned(root, path):
        rep.block('Agent门禁记录位于受管范围之外，未读取其内容')
        return
    try:
        data = json.loads(read_text(path), object_pairs_hook=unique_evidence if relocating else None)
    except (ValueError, OSError, RecursionError) as exc:
        rep.block(f"{rel} 不是合法 JSON:{exc}")
        return
    if not isinstance(data, dict):
        rep.block(f"{rel} 结构非法:顶层必须是对象(见 project-conventions §3.3)")
        return
    if not data:
        rep.block(f"{rel} 结构非法:没有任何门禁条目(至少要有 reasoning_gate)")
        return

    bad: list[str] = []
    refs: set[str] = set()
    for gate_name, entry in data.items():
        if not isinstance(entry, dict):
            bad.append(f"{gate_name} 不是对象")
            continue
        status = entry.get("status")
        if status not in GATE_STATUSES:
            bad.append(f"{gate_name}.status={status!r} 不在 {'/'.join(GATE_STATUSES)} 内")
        if relocating and status == 'failed':
            rep.block(f'迁移不能解除未通过的门: {gate_name}.status=failed')
        evidence = entry.get('evidence', [])
        if not isinstance(evidence, list):
            bad.append(f"{gate_name}.evidence 必须是数组")
        elif relocating:
            if (status == 'passed' and not evidence) or not all(isinstance(p, str) and p for p in evidence):
                rep.block(f'迁移门证据未核实: {gate_name}')
            else:
                refs.update(evidence)
        if "reviewed_at" in entry and not isinstance(entry["reviewed_at"], str):
            bad.append(f"{gate_name}.reviewed_at 必须是字符串")
    if bad:
        rep.block(f"{rel} 结构非法:" + "; ".join(bad[:6]))
    return refs


# ------------------------------------------------------- C10 目录拓扑 / C11 落位
def _top_dirs_with_files(root: Path) -> list[str]:
    """顶层目录名(只算真正装了文件的;空目录不构成"产物散落")。"""
    scope = _workspace_scope()
    root = scope.audit_root(root)
    out: list[str] = []
    for d in sorted(root.iterdir()):
        if not scope.is_owned(root, d) or not d.is_dir():
            continue
        if any(scope.walk_files(root, d)):
            out.append(d.name)
    return out


def _severity(rep: Report, level: str, msg: str) -> None:
    rep.block(msg) if level == "block" else rep.warn(msg)


def check_dir_topology(root: Path, schema: Schema, rep: Report) -> None:
    """C10:目录拓扑 = schema 声明的【目标拓扑】,不是磁盘现状的抄本(§1.6)。

    三条子检查:
      C10a 存在未声明的顶层目录 —— 六块骨架之外还冒出了目录
      C10b 顶层目录名不合规 —— 必须匹配 `<两位数字>_<全大写英文类别>`(§1.2);
           编号是**类别代号**,不再表示关卡顺序(v1.3 起)
      C10c schema 声明的类别目录在盘上不存在 —— 幽灵目录(可能是笔误,也可能还没开工)
    """
    root = _workspace_scope().audit_root(root)
    schema = schema_for_scope(root, schema)
    declared = {schema.state_dir, *schema.doc_dirs, *schema.aux_dirs, *schema.stage_artifact_dirs}
    present = _top_dirs_with_files(root)
    ignored = {
        n for n in present
        if n.startswith(".") or n.startswith("_") or n.endswith(schema.free_zone_suffixes)
        or n in schema.ignore_dirs
    }
    unknown = [n for n in present if n not in declared and n not in ignored]

    if unknown:
        _severity(
            rep, schema.dir_topology_severity,
            f"存在 {len(unknown)} 个未声明的顶层目录:" + "、".join(f"`{n}`" for n in unknown[:8])
            + " —— schema 的 doc_dirs 是【目标拓扑白名单】(§1.6),六块骨架之外的产物应放"
              "所属类别目录下该任务的 `<任务名>_IP/`(自由区,不占编号),无归属的放顶层 `_work/`;"
              "或先把该目录声明进 schema 并记一条 D-00N",
        )
    else:
        rep.ok("目录拓扑:没有未声明的顶层目录")

    bad_names = [n for n in present if n not in ignored and not schema.dir_name_re.match(n)]
    if bad_names:
        _severity(
            rep, schema.dir_name_severity,
            f"{len(bad_names)} 个顶层目录名不合规:" + "、".join(f"`{n}`" for n in bad_names[:8])
            + f" —— 顶层目录名必须匹配 `{schema.dir_name_pattern}`"
              "(两位数字 + `_` + 全大写英文类别,见 §1.2);"
              "临时/实验目录请改用自由区名:`_` 开头(如 `_work/`)或该任务的 `<任务名>_IP/`",
        )
    else:
        rep.ok(f"目录拓扑:{len(present) - len(ignored)} 个顶层目录命名合规")

    bad_decl = [d for d in schema.doc_dirs if not schema.dir_name_re.match(d)]
    if bad_decl:
        rep.warn(
            "schema 的 doc_dirs 里有不合规目录名(§1.2):"
            + "、".join(f"`{d}`" for d in bad_decl[:6]) + f" —— 应匹配 `{schema.dir_name_pattern}`"
        )

    required_dirs = schema.stage_artifact_dirs
    if schema.name == '3d-asset':
        # An editable 3D asset does not require a render output directory (C5/C12).
        required_dirs.discard('05_OPS')
    absent = sorted(d for d in required_dirs if not (root / d).is_dir())
    if absent:
        rep.warn(
            "schema 声明的类别目录在盘上不存在(可能是尚未开工,也可能是幽灵目录 —— 检查拼写):"
            + "、".join(f"`{d}`" for d in absent[:8])
        )


def _placement_ok(top: str, relposix: str, allow: set[str]) -> bool:
    """落位是否合规:顶层目录名 / 相对路径前缀 / glob 三种匹配(§1.4)。"""
    if top in allow:
        return True
    for a in allow:
        if relposix == a or relposix.startswith(a + "/"):
            return True
        if fnmatch.fnmatch(relposix, a):
            return True
    return False


def check_artifact_placement(root: Path, schema: Schema, rep: Report) -> None:
    """C11:同一类产物只有一个家(§1.4)。

    落位规则由管线 schema 的 `artifact_placement` 声明
    (扩展名 → 允许出现的**非自由区**位置),core 只负责执行。
    每个允许值按三种方式匹配:
      ① 顶层目录名 —— `"05_OPS"` 匹配 `05_OPS/**`
      ② 相对路径前缀 —— `"02_PROJ/blender"` 匹配 `02_PROJ/blender/**`
      ③ glob —— `"05_OPS/*_V?.mp4"`
    **自由区天生豁免**:`_work/`、`_raw/`(`_` 前缀)与 `<任务名>_IP/`(`_IP` 后缀),
    任意层级,里面放什么都不查(§1.5)。
    没声明 artifact_placement 的管线直接跳过,老项目不受影响。
    """
    if not schema.artifact_placement:
        return
    scope = _workspace_scope()
    root = scope.audit_root(root)
    bad: dict[tuple[str, str], list[str]] = {}
    total = 0
    files = tuple(scope.walk_files(root))
    for ext, allowed in schema.artifact_placement.items():
        allow = set(allowed)
        for p in files:
            if not scope.glob_match(p.name, f'*{ext}'):
                continue
            rel = p.relative_to(root)
            if rel.parts[0].startswith(".") or _in_free_zone(rel, schema.free_zone_suffixes):
                continue
            total += 1
            relposix = rel.as_posix()
            top = rel.parts[0] if len(rel.parts) > 1 else "(项目根)"
            if _placement_ok(top, relposix, allow):
                continue
            bad.setdefault((ext, top), []).append(relposix)
    if bad:
        detail = "; ".join(
            f"{ext} 在 `{top}/` 有 {len(files)} 个(如 `{files[0]}`)"
            for (ext, top), files in sorted(bad.items(), key=lambda kv: -len(kv[1]))
        )
        version = scope.layout_roots(root)['version']
        hints = []
        for ext in sorted({ext for ext, _ in bad}):
            allowed = schema.artifact_placement[ext]
            if version >= 1:
                allowed = [p for p in allowed if p.split('/')[0] != '04_ASSETS']
            hints.append(f"{ext} → " + ('、'.join(allowed) if allowed else '无受管正式位置，核对共享资产范围'))
        if version >= 2:
            guidance = 'v2 的 05_OPS/ 仅存工作输出；获准发布的版本归 ../DELIVERABLES/。'
        else:
            guidance = '旧布局按当前管线声明确定交付目录。'
        _severity(rep, schema.placement_severity,
                  f'产物落位违规:{detail}。{guidance}受管产物允许位置:{"; ".join(hints)}')
    else:
        rep.ok(f"产物落位:{total} 个受管产物都在声明目录内({', '.join(schema.artifact_placement)})")


# ------------------------------------------------------- C12 交付物唯一家
def check_deliverable(root: Path, text: str, schema: Schema, rep: Report) -> str | None:
    """C12: return the selected path only when it is an actual, valid delivery reference."""
    root = _workspace_scope().audit_root(root)
    schema = schema_for_scope(root, schema)
    if not schema.deliverable_dirs and not getattr(schema, 'shared_product_delivery', False):
        return
    label = schema.deliverable_label
    shared_delivery = getattr(schema, 'shared_project_delivery', False)
    matches = re.findall(rf"(?m)^[ \t]*(?:[-*][ \t]+)?{re.escape(label)}[ \t]*[:：][ \t]*([^\r\n]*)", text)
    if len(matches) > 1:
        rep.block(f'{label} 须为唯一一行，不得同时登记多个版本或未发布状态')
        return
    if not matches:
        rep.block(
            f"{schema.state_file} 缺少 `{label}：<相对路径>` 行；未发布时填写 `{label}：未产出`"
        )
        return
    raw = matches[0].strip()
    if not shared_delivery:
        raw = raw.rstrip('。，,;；')
        # Legacy records may append one parenthesized note. Never discard a
        # second location or a contradictory release status as commentary.
        note = re.fullmatch(r'([^（）()【】]+?)[ \t]*(（[^（）]+）|\([^()]+\)|【[^【】]+】)', raw)
        if note:
            if re.search(r'[/\\`]|未产出|最终交付物', note[2]):
                rep.block(f'{label} 的说明中有其他路径或交付状态，须核实唯一版本')
                return
            raw = note[1]
    if len(raw) >= 2 and raw.startswith('`') and raw.endswith('`'):
        raw = raw[1:-1]
    if raw == '未产出' or (not shared_delivery and raw in ('', '无', 'none', 'None', 'N/A', '-')):
        rep.ok(f"{label}:尚未产出(允许)")
        return
    if not raw or re.search(r'[\s`]', raw):
        rep.block(f'{label} 须完整填写一个相对路径或“未产出”，不得混填')
        return
    if shared_delivery:
        scope = _workspace_scope()
        layout = scope.layout_roots(root)
        published = layout['shared_roots']['deliverables']
        relative = Path(raw)
        # Allow only the leading parent hop to the shared container; keep other
        # components lexical so ownership sees junctions and subsequent '..'.
        if (relative.parts[:2] != ('..', published.name)
                or not scope.ascii_relative_path(raw.replace('\\', '/')[3:].removesuffix('/'))):
            rep.block(f'{label} 须填写 ../DELIVERABLES/ 下的相对路径；未发布时记录未产出')
            return
        target = layout['container'].joinpath(*relative.parts[1:])
        if (target != published and target.is_relative_to(published)
                and scope.is_owned(layout['container'], target)
                and ((target.is_file() and target.stat().st_size > 0) or (target.is_dir()
                     and any(f.stat().st_size > 0 for f in scope.walk_files(published, target))))):
            rep.ok(f'{label} = `{raw}`；已选发布路径可用，不代签验收')
            return raw
        rep.block('新v2最终发布交付须指向DELIVERABLES内的非空文件或含非空文件的发布包，不能指向根目录、空包或链接；未发布时记录未产出')
        return
    if not (root / raw).exists():
        rep.block(f"{label} 指向的路径不存在:`{raw}` —— 交付物必须真实落盘")
        return
    if getattr(schema, 'shared_product_delivery', False):
        scope = _workspace_scope()
        shared = scope.layout_roots(root)['shared']
        if scope.is_shared_reference(root, root / raw) and (root / raw).resolve().is_relative_to((shared / 'PRODUCT').resolve()):
            rep.ok(f'{label} = `{raw}`；共享PRODUCT引用可用，不据此认证质量或门通过')
            return raw
    if not _workspace_scope().is_owned(root, root / raw):
        rep.block('交付引用越界或经过链接，不能按Agent交付目录通过: ' + raw)
        return
    homes = schema.deliverable_dirs or []
    if not any(raw == d or raw.startswith(d + "/") for d in homes):
        rep.block(
            f"{label} `{raw}` 不在任何交付目录之下(声明的是 {'、'.join(f'`{d}/`' for d in homes)})"
            "；应按旧布局的实际交付范围填写，不得使用实验目录"
        )
        return
    where = next(d for d in homes if raw == d or raw.startswith(d + "/"))
    rep.ok(f"{label} = `{raw}`(位于交付目录 `{where}/`)")
    return raw


# ------------------------------------------------------------- schema 自动识别
PIPELINE_MARKER_RE = re.compile(
    r"^[ \t]*(?:<!--[ \t]*)?(?:pipeline|管线|schema)[ \t]*[:：][ \t]*([^\r\n]*)", re.MULTILINE
)


def find_state_files(root: Path, schemas: dict[str, Schema]) -> list[Path]:
    """在项目根与其一级子目录里找 schema 声明的状态文档(不写死 00_docs)。"""
    scope = _workspace_scope()
    layout = scope.layout_roots(root)
    root = layout['agent']
    if layout['version'] >= 2:
        # A work copy cannot replace the authoritative state in a marked layout.
        candidates = {root / schema.state_rel for schema in schemas.values()}
        return sorted(f for f in candidates if scope.is_owned(root, f) and f.is_file())
    names = sorted({s.state_file for s in schemas.values()})
    found: list[Path] = []
    for base in [root, *(d for d in sorted(root.iterdir()) if scope.is_owned(root, d) and d.is_dir())]:
        for n in names:
            f = base / n
            if scope.is_owned(root, f) and f.is_file():
                found.append(f)
    return found


def match_pipeline(value: str, schemas: dict[str, Schema]) -> list[str]:
    v = value.strip().lower()
    return [n for n, s in schemas.items() if v == n.lower() or v in (a.lower() for a in s.aliases)]


def detect_schema(root: Path, schemas: dict[str, Schema], *, requested: str | None = None) -> tuple[str | None, str]:
    """返回 (schema 名, 判定依据)。判不出来时名称为 None。"""
    root = _workspace_scope().audit_root(root)
    # ① An explicit declaration must be understood, even with --schema. Repeated
    # aliases of the same pipeline agree; incompatible declarations do not.
    hits: set[str] = set()
    for f in find_state_files(root, schemas):
        for value in PIPELINE_MARKER_RE.findall(read_text(f)):
            value = value.strip().removesuffix('-->').strip()
            found = match_pipeline(value, schemas)
            if len(found) != 1:
                return None, f'{f.relative_to(root)} 的管线标记未知或有歧义：{value!r}'
            hits.update(found)
    if len(hits) > 1:
        return None, f"标记互相冲突:{', '.join(sorted(hits))}"
    if hits:
        declared = next(iter(hits))
        if requested and requested != declared:
            return None, f'管线标记 {declared} 与 --schema {requested} 冲突'
        return declared, '状态文档里的管线标记'
    if _workspace_scope().layout_roots(root)['version'] >= 2:
        return None, 'v2 主状态缺少管线标记，不按目录推断'
    if requested:
        return requested, '旧项目无管线标记，按 --schema 指定'

    # ② 关卡产物路径命中数。
    #    v1.3 起六块骨架对所有管线一致,`doc_dirs` 再也不能用来区分管线了 ——
    #    能区分的只剩"这个项目真的产出了哪些关卡产物"。
    deep = {
        n: sum(1 for st in s.stages for a in st.artifacts if _workspace_scope().is_owned(root, root / a) and (root / a).exists())
        for n, s in schemas.items()
    }
    best = max(deep.values()) if deep else 0
    if best > 0:
        top = sorted(n for n, v in deep.items() if v == best)
        if len(top) == 1:
            return top[0], f"关卡产物路径命中({top[0]}={best}/" + ", ".join(f"{n}={v}" for n, v in sorted(deep.items())) + ")"
        return None, "关卡产物路径命中打平(" + ", ".join(f"{n}={deep[n]}" for n in top) + ")"

    # ③ 目录特征(旧行为兜底:doc_dirs 各不相同的管线仍可据此判定)
    scores = {n: sum(1 for d in s.doc_dirs if (root / d).is_dir()) for n, s in schemas.items()}
    ranked = sorted(scores.items(), key=lambda kv: kv[1], reverse=True)
    if not ranked or ranked[0][1] == 0:
        return None, "目录特征不足以判定"
    if len(ranked) > 1 and ranked[1][1] == ranked[0][1]:
        return None, "目录特征打平(" + ", ".join(f"{n}={v}" for n, v in ranked) + ")"
    return ranked[0][0], f"目录特征({', '.join(f'{n}={v}' for n, v in ranked)})"


# ------------------------------------------------------------------------ main
def schema_for_scope(root: Path, schema: Schema) -> Schema:
    """Project the legacy schema for the new workspace without changing serialized schemas or IDs."""
    layout = _workspace_scope().layout_roots(root)
    if layout['kind'] != 'ascii-shared' or (getattr(schema, 'workspace_profile', None) == 'ascii-shared' and getattr(schema, 'layout_version', 1) == layout['version']):
        return schema
    from copy import deepcopy
    current = deepcopy(schema)
    current.workspace_profile = 'ascii-shared'
    current.layout_version = layout['version']
    current.shared_project_delivery = layout['version'] >= 2 and bool(schema.deliverable_dirs)
    current.shared_product_delivery = any(str(p).startswith('04_ASSETS/PRODUCT') for p in schema.deliverable_dirs or [])
    def owned(relative):
        return str(relative).replace('\\', '/').split('/')[0] != '04_ASSETS'
    current.doc_dirs = [p for p in current.doc_dirs if owned(p)]
    current.aux_dirs = [p for p in current.aux_dirs if owned(p) and p != '06_COLLAB']
    current.required_files = [p for p in current.required_files if owned(p)]
    current.artifact_globs = [p for p in current.artifact_globs if owned(p)]
    if current.deliverable_dirs:
        current.deliverable_dirs = [p for p in current.deliverable_dirs if owned(p)]
    for stage in current.stages:
        stage.artifacts = [p for p in stage.artifacts if owned(p)]
    if layout['version'] >= 2:
        shared_required = {'README.md':'../README.md', '00_SPEC/project_spec.md':'../DOCS/project_spec.md'}
        current.required_files = [shared_required.get(path, path) for path in current.required_files]
        for stage in current.stages:
            stage.artifacts = [path for path in stage.artifacts if not path.startswith('01_DOC/') and path != '00_SPEC/project_spec.md']
    return current


def required_reference_available(root: Path, relative: str) -> bool:
    scope = _workspace_scope()
    layout = scope.layout_roots(root)
    if layout['version'] >= 2 and relative in ('../README.md', '../DOCS/project_spec.md'):
        container = layout['container']
        path = container / relative[3:]
        try:
            if not scope.is_owned(container, path) or not path.is_file():
                return False
            with path.open('rb'):
                return True
        except OSError:
            return False
    return scope.is_owned(root, root / relative)


def check_ascii_paths(root: Path, rep: Report) -> None:
    scope = _workspace_scope()
    layout = scope.layout_roots(root)
    if layout['kind'] != 'ascii-shared':
        return
    bad = []
    for path in scope.walk_paths(layout['agent']):
        relative = path.relative_to(layout['agent'])
        if not scope.ascii_relative_path(relative):
            bad.append(relative.as_posix())
    if bad:
        rep.block('Agent新布局路径须使用ASCII英文安全名称: ' + ', '.join(bad[:8]))
    else:
        rep.ok('Agent新布局路径ASCII检查通过；未扫描人工或共享区')
    if not str(layout['container']).isascii():
        rep.warn('项目容器绝对路径含非ASCII祖先；插件调用须另核ASCII工作根，不自动改名')


def validate_project(root: Path, schema: Schema, tol: int, rep: Report, *, relocation=None) -> None:
    root = _workspace_scope().audit_root(root)
    schema = schema_for_scope(root, schema)
    check_ascii_paths(root, rep)
    state = root / schema.state_dir / schema.state_file
    if not state.exists():
        rep.block(f"找不到 {schema.state_rel} —— 这不是标准项目,或项目根目录传错了")
        return

    if not _workspace_scope().is_owned(root, state):
        rep.block('Agent状态文档位于受管范围之外，未读取其内容')
        return
    missing_required = [f for f in schema.required_files if not required_reference_available(root, f)]
    if missing_required:
        msg = "缺少 schema 声明的必需文件:" + ", ".join(f"`{m}`" for m in missing_required)
        if schema.required_severity == "block":
            rep.block(msg)
        else:
            rep.warn(msg)

    text = read_text(state)
    times = {} if relocation is not None else None
    stated = check_state_freshness(root, state, text, tol, schema, rep, times)
    check_dir_topology(root, schema, rep)
    refs = check_referenced_paths(root, text, schema, rep)
    check_artifact_placement(root, schema, rep)
    delivery = check_deliverable(root, text, schema, rep)
    check_gate_order(root, text, schema, rep, delivery=delivery or '')
    check_decisions(root, stated, schema, rep)
    check_gate_records(root, schema, rep)
    gate_refs = check_gates_json(root, schema, rep, relocating=relocation is not None)
    if relocation is not None:
        check_relocation(root, schema, refs, gate_refs or set(), times, tol, relocation, rep)


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser(prog="validate_state", description="状态一致性检查(core 校验器 + 管线 schema)")
    ap.add_argument("project_root", nargs="?", help="项目根目录(含 00_SPEC/ 等状态目录);省略则只做 skill 自检")
    ap.add_argument("--schema", help="管线 schema 名(scripts/production/schemas/<名>.json);省略则自动识别")
    ap.add_argument("--tolerance", type=int, default=None, help="产物比状态“新”多少秒算漂移(默认取 schema 的 tolerance_seconds)")
    ap.add_argument("--json", action="store_true", help="输出 JSON")
    ap.add_argument('--relocate', metavar='SHA256', help='交出时独立保留的 SHA-256：采用路径 UTF-8、零字节、标准输入的原快照字节')
    ap.add_argument('--adopted', metavar='PATH', help='交出时已确认的采用版（容器相对路径）')
    args = ap.parse_args()
    relocation = None
    if args.relocate is not None:
        if not args.project_root or args.tolerance is not None:
            ap.error('迁移复核须指定项目根且不得改动时间容差')
        relocation = (args.relocate, args.adopted)
    elif args.adopted is not None:
        ap.error('--adopted 仅用于 --relocate')

    try:
        schemas = load_schemas()
    except (OSError, ValueError, SchemaError) as exc:
        print(f"管线 schema 加载失败:{exc}")
        return 2
    if not schemas:
        print(f"找不到任何管线 schema:{SCHEMA_DIR}")
        return 2

    schema = None
    if args.schema:
        schema = schemas.get(args.schema)
        if schema is None:
            print(f"未知的管线 schema:{args.schema}(可用:{', '.join(sorted(schemas))})")
            return 2

    skill_dir = Path(__file__).resolve().parents[2]
    rep = Report()

    if args.project_root:
        root = Path(args.project_root).expanduser().absolute()
        if not root.is_dir():
            print(f"项目根目录不存在: {root}")
            return 2
        try:
            root = _workspace_scope().audit_root(root)
        except (OSError, ValueError, RuntimeError) as exc:
            print(f"项目管理范围不明确: {exc}")
            return 2
    else:
        root = None

    check_skill_refs(skill_dir, rep)
    check_orphans(skill_dir, rep)

    if root is not None:
        name, why = detect_schema(root, schemas, requested=args.schema)
        if name is None:
            rep.block(f'管线 schema 识别失败({why})。请核实主状态标记；仅无标记旧项目可用 --schema 指定管线')
        else:
            schema = schemas[name]
            tol = args.tolerance if args.tolerance is not None else schema.tolerance
            validate_project(root, schema, tol, rep, relocation=relocation)

    if args.json:
        print(json.dumps(
            {"project": str(root) if root else None, "blocks": rep.blocks, "warns": rep.warns, "passes": rep.passes},
            ensure_ascii=False, indent=2,
        ))
    else:
        print("== validate_state ==")
        print(f"项目: {root if root else '(仅 skill 自检)'}")
        for m in rep.passes:
            print(f"  [PASS ] {m}")
        for m in rep.warns:
            print(f"  [WARN ] {m}")
        for m in rep.blocks:
            print(f"  [BLOCK] {m}")
        print(f"== 结果: {len(rep.blocks)} BLOCK / {len(rep.warns)} WARN ==")
        if rep.blocks:
            print("→ 状态记录存在不一致:续作前须核对实际产物及人工完成范围;只读复盘保留发现,不修改原项目。")

    return 1 if rep.blocks else 0


if __name__ == "__main__":
    raise SystemExit(main())
