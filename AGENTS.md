# AGENTS.md

本仓库为 **Godot 4.8+（Forward+ / Jolt Physics）+ Blender 5.x + Python 3** 驱动的 Backrooms（Cluster I）写实 PBR 项目。当前包含两套**互不连通、各自独立加载**的场景：
- **Level 185 — "The Next Train to Depart From Platform _____" 试点区**（双拱维多利亚车站 4+4 站台、翻牌时刻表、可上车厢漫游，**当前默认主入口 `run/main_scene`**，规范见 [level-185-pilot.md](.agents/level-185-pilot.md)）。
- **Level 0 — "Threshold" 无限 3D 多楼层流式漫游**（完整保留，显式加载 `level0_infinite.tscn` / `room0_archive.tscn` 启动）。

本文件作为精简入口索引，详细工程规范已按主题拆分至 `.agents/` 目录。

---

## 规范目录索引（按任务按需必读）

| 规范文档 | 核心覆盖范围 | 何时必读 |
| :--- | :--- | :--- |
| [vision-and-aesthetics.md](.agents/vision-and-aesthetics.md) | 项目定位、Cluster I / Level 0 OG 视觉语言、UE5 级写实红线、极简第一人称漫游标准 | 调整美术风格、新增层级/变体、改动相机或场景氛围前 |
| [lighting-and-rendering.md](.agents/lighting-and-rendering.md) | Forward+ 全实时光影栈、148 槽阴影图集、D3D12/Jolt 上限、禁用 `SDFGI`、`blend_mul` 墙脚接触阴影、双层灯具与淡出铁律 | 修改环境光照、灯具预制件、后处理或排查阴影/黑屏问题前 |
| [procedural-world-and-architecture.md](.agents/procedural-world-and-architecture.md) | `2.40m` / `3.60m` 模数、防漏光几何细分与暗腔封闭、32 模块预制件体系、流式区块与分楼层灯光裁剪、互斥错位门洞、跨层 Shader 与 NaN 防护 | 修改建筑几何、程序化生成器、楼梯间或自定义 `.gdshader` 前 |
| [asset-pipeline.md](.agents/asset-pipeline.md) | 目录职责边界、Blender `.blend → .glb` 导出硬规约、`glb_post_import.gd` 后处理、贴图导入合规与抗摩尔纹 | 新增/修改 3D 模型、贴图、材质或导入配置前 |
| [commands-and-verification.md](.agents/commands-and-verification.md) | 贴图/模型/预制件/场景全流程重建命令、常见渲染与流式故障速查、提交前验收清单 | 每次重建资产、排查回归或准备提交变更前 |
| [level-185-pilot.md](.agents/level-185-pilot.md) | Level 185 试点区空间坐标/站台股道/砖拱廊/编组与可进入车厢/翻牌板数据、重建命令、物理测试与 CC BY-SA 署名 | 修改 Level 185 任何几何、列车、记分牌、材质、光影或主入口前 |

---

## 不可违背的顶层红线（速览）

1. **写实直出**：坚持 UE5 ArchViz 级 PBR（`AgX` + 物理尺度），**禁止** VHS/CRT 滤镜、血迹与廉价恐怖杂物；默认无 HUD 纯净漫游。
2. **100% 运行时实时光影**：严禁整图离线烘焙与 `SDFGI`；必须采用 Full-Res `SSIL` + `SSAO` + `Hi-Z SSR` + 局部 `ReflectionProbe`（`AMBIENT_DISABLED`）+ 148 槽位置阴影图集 + 分楼层/楼梯间智能灯光裁剪。
3. **阴影与渲染稳定性**：室内光源必须满足 `distance_fade_shadow >= distance_fade_begin`；墙脚地毯接触阴影使用视角无关 `blend_mul` 裙边（Godot 4 `Decal` 不作用于自定义 Shader）；D3D12 `max_resource_descriptors ≥ 262144`、Jolt `max_bodies ≥ 32768`；Shader 严禁 `pow(<=0, y)`。
4. **防漏光几何与空间拓扑**：墙/柱立面细分 `≤ 0.35m` 且关闭建筑 LOD；墙顶/底双端气密封闭；程序化区块奇偶边界门洞严格互斥以控制最大直线视距。
5. **统一资产交换**：仅以 `assets/models/*.glb`（`export_image_format="NONE"` + `glb_post_import.gd`）与独立 2K PBR 贴图（BPTC + Mipmap + `configure_imports.py` 校验）交付引擎；不提交 `.godot/`、`__pycache__/`、`*.blend1`。

---

## 常用快速验证命令

```powershell
# 校验全部模型/贴图导入合规（纯标准库，系统 python 为商店占位时可用 Blender Python）
python tools/configure_imports.py

# 无头零报错启动自检（默认主入口为 Level 185，另两个为保留的 Level 0 场景）
godot --headless --path . --quit-after 2
godot --headless --path . --quit-after 2 res://scenes/main/level0_infinite.tscn
godot --headless --path . --quit-after 2 res://scenes/main/room0_archive.tscn

# D3D12 真显卡回归：Level 185 物理遍历+防黑屏 与 Level 0 1152 帧流式防黑屏
godot --path . --resolution 1280x720 --script res://tests/level185_pilot.gd
godot --path . --resolution 640x360 --script res://tests/level0_streaming.gd
```
