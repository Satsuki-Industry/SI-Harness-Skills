# 双视图本地准备

仅在获准写入新目录后使用[视图准备工具](../../scripts/generation/prepare_tripo_views.py)。从本 Skill 根目录运行：

```text
python -B scripts/generation/prepare_tripo_views.py --manifest <切图目录/split_manifest.json> --output-dir <新的CLI输入目录>
```

仅接收 `dual` 切图回执和原始 PNG。核实同一 `object_id`、明确正面与物体左侧或右侧、源文件 SHA-256 及回执目录边界。两张图须来自不同文件；同一路径或同一文件的硬链接不能充当两个视图。独立文件即使字节相同也可准备，实际视角仍须另验。

准备工具依赖 Pillow，建目录前检查 PNG 结构并解码像素。缺少依赖或任一输入无效时停止，不创建输出。通过后向新目录复制原字节并写入 `cli_inputs.json`，不覆盖原件或已有目录，不联网、不执行 Tripo。回执不证明物体身份、正交、补全或视觉质量。
