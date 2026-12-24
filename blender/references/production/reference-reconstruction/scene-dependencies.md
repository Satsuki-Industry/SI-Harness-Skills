# 场景外部资源与来源复核

[依赖检查器](../../../scripts/production/reference-reconstruction/scene_dependencies.py)区分运行时资源、内嵌副本和来源记录。只读检查不加载引用目标、不解析路径、不联网、不递归扫描或重连。采集与复验只针对获准工程，原始清单含本机路径，保留在内部证据。与[独立重开及改款](../workshop/handoff.md)分开检查，不能从清单通过推断异机可用。

## 采集与输入

在获准的 Blender 检查进程导入 `scene_dependencies`，调用 `data = scene_dependencies.capture()`；离线调用 `scene_dependencies.review(data)`。采集当前文件中数据块的引用，不限活动镜头；场景外或隐藏数据也可能出现。只依据 Blender 元数据，不以扩展名推断类型。示例为两种用途共用路径：

```json
{
  "complete": true,
  "references": [
    {"kind":"weak", "owner":"materials:old", "path":"//props.blend", "state":"unverified"},
    {"kind":"library", "owner":"libraries:props", "path":"//props.blend", "state":"missing"},
    {"kind":"image", "owner":"images:label", "path":"//label.png", "state":"packed"},
    {"kind":"cache", "owner":"cache_files:abc", "path":"//body.abc", "state":"present"}
  ]
}
```

- `complete` 仅指本次约定采集范围是否完整。`false` 须复核；没有采集不能伪报空表。每条以类别、数据块和原路径三元组定位；同一三元组重复或状态冲突报错。路径按字面比较，不将不同库内的相对路径视为已核实的同一文件。
- `library` 是库引用；`image/font/movie/sound/volume/cache` 是贴图、字体、影片、声音、体积和缓存文件。`weak` 是已追加资产留下的来源线索，即便来源消失也不独立判缺件。`unknown` 表示用途无法确定，如未归属的原始路径、找不到的库内 ID 或没有使用者的残留库。弱来源或打包记录不能抵扣同路径的其他用途。
- `packed` 指记录有内嵌资料，非解码成功。`present/missing` 仅在有独立证据证明运行资源可用或确实缺失时填写；文件未获准检查、权限错误、序列未核全、只见路径或没有外链证明时均用 `unverified`。脚本只直接据库的缺失标志报告缺失；其余外部文件需在独立重开时核实真实加载来源和所需帧，在本次检查输入注明核实结果并保留依据，不改原始采集。序列与 UDIM 不因单个内嵌成员判断完整。
- 运行资源确实缺失或输入契约错误为 `FAIL`；未验证运行项、任何未知用途或不完整采集为 `REVIEW_REQUIRED`。例如上例失败的是库引用，不是来源。`counts` 中七种运行类别与 `weak/unknown` 按记录计，状态数仅统计运行项；`unique_paths` 是非空字面路径数，不能用作缺失文件数。`details` 优先列缺失和未决，最多 64 条，`index` 从 0 起对应原数组，`omitted` 为未展示条数；不回显本机路径和所有者。超过 50,000 条拒绝，按来源分组复核，不能拿部分通过代替全量。

## 旧快照适配

同一版本的冻结记录可直接传 `review({"legacy_info": info, "legacy_reuse": reuse})`，其中 `info`、`reuse` 是已解析的对象，非路径。前者需 `external/libraries/missing` 路径数组；后者需 `external` 路径数组、`weak` 来源路径到名称数组的映射，以及 `linked/unpacked` 名称数组。事先核实文件摘要和两次采集关系，工具不鉴证来源。

两次原始路径记录按路径取较大频次，不相加。名称与路径未逐项绑定，故旧输入至少待复核。`legacy.raw_occurrences` 是第一份的原始条数，`legacy.raw_missing` 不等于运行缺件；原始缺失路径与库路径完全一致时才额外报该库缺失。若 52 条同路径记录、104 条弱来源线索、没有库和缺失项，则为一个字面路径、52 条未归属、104 条弱来源、0 项已证实缺失；不能解释成 52 个失效文件或无依赖。旧适配的 `index` 仅为展开顺序。

采集覆盖数据块文件字段和 Blender 提供的路径列表，不能排除脚本、插件、环境变量、外部色彩配置、程序化生成路径或未被此 API 列出的模拟帧。需要时另核逐帧缓存、打包内容、授权和跨机回读，未验证部分不得放行。
