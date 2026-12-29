# Level 185 — "The Next Train to Depart From Platform _____" 试点区工程规范

本文件定义 Level 185 试点区域（固定手工装配、非流式区块）的空间拓扑、坐标与碰撞约定、列车编组与可进入车厢、翻牌记分牌数据、光影规则、资产重建命令、常见陷阱以及 CC 许可署名。

权威设定来源：[The Backrooms Wiki — Level 185](https://backrooms-wiki.wikidot.com/level-185)（作者 Greggita Mahayfaio / Boring Talking，CC BY-SA 3.0）。参考视觉：维多利亚式双拱火车棚（国王十字车站 1980 年代风貌、黄砖拱廊、天窗采光、BR 蓝灰涂装黄色车头列车与黑白/黑底黄字翻牌时刻表）。

---

## 1. 入口、边界与范围铁律

- **默认主场景**：`project.godot` 的 `run/main_scene = "res://scenes/main/level185_pilot.tscn"`。直接运行项目即出生在 Level 185 站前厅南侧（`Player` 出生点 `(-2.85, 0.05, 15.4)`，位于 1 站台中轴线上，朝北看向站场与翻牌板）。
- **Level 0 完整保留、互不连通**：
  - `scenes/main/level0_infinite.tscn` 与 `scenes/main/room0_archive.tscn` 原样保留，可通过命令行显式加载启动。
  - **禁止**在 Level 185 中添加通往 Level 0 / L90 / L159 或其他层级的传送门、切场景触发器或跨层级列车旅行；两个层级不会同时加载。
- **静态试点**：列车全部静止停靠，无列车行驶/发车动画；机车驾驶室门锁死（实体碰撞封闭，不可进入）。
- **边界封闭**：
  - 南侧主入口端墙位于 `Z = +18`（三孔拱形双开木门均关闭，带实体碰撞，阻挡玩家离开；上方为巨大半圆玫瑰/扇形铁棂采光窗 `lunette`）。
  - 北侧轨道延伸端墙位于 `Z = -114`（6 个股道延续拱洞后接深黑衬砌延伸喉管，视觉无限延伸且阻挡玩家继续前行）。
  - 两侧外墙位于 `X = ±29.4`。

---

## 2. 空间坐标与几何拓扑（单位：米，Godot 世界坐标）

### 2.1 双拱屋面与结构

| 项目 | 数值 / 约定 |
| :--- | :--- |
| 室内净宽范围 | `X ∈ [-29.4, +29.4]` |
| 纵向范围 | `Z ∈ [-114.0, +18.0]`（其中南侧站前厅 `Z ∈ [+12, +18]`） |
| 双筒拱中心 | `X = -15.0`（西拱）、`X = +15.0`（东拱） |
| 起拱高度 `Y_SPRING` | `6.0 m` |
| 拱半径 `R_SPAN` | `14.4 m`（拱顶最高 `Y = 20.4 m`） |
| 中央谷沟/砖矮墙 | 沿 `X = 0` 双拱交汇处设谷沟盖板与砖砌 parapet |
| 屋面子构件 | `l185_roof_glass_skin`（天窗玻璃面）、`l185_roof_slate_skin`（外坡石板瓦段）、`l185_roof_glazing_bars`（铁棂格构）、主/次铁桁架肋 `l185_arch_rib_primary` / `l185_arch_rib_secondary` |

### 2.2 股道与站台（边缘对齐、零重叠拼接）

- **轨顶高度 `rail_top = -0.915 m`**；股道枕木/道砟地面碰撞面 `Y = -1.06 m`。
- **站台面标高 `Y = 0.0 m`**；站台边缘距相邻股道中心水平距离严格为 **`1.80 m`**。
- **6 条股道中心 `X`**：`-23.1, -15.0, -6.9, +6.9, +15.0, +23.1`（每座筒拱下 3 条股道）。股道南端在 `Z ≈ 11.35` 设红色缓冲止挡器（`buffer_stop`）。
- **8 座站台**（净宽均为 `4.5 m`，纵向 `Z ∈ [-114, +12]`，长 `126 m`）：

| 站台编号 | 中心 `X` | X 跨度区间 | 西侧相邻股道 | 东侧相邻股道 |
| :--- | :--- | :--- | :--- | :--- |
| `4` | `-27.15` | `[-29.40, -24.90]` | 外墙 `X=-29.4` | `-23.1` |
| `3` | `-19.05` | `[-21.30, -16.80]` | `-23.1` | `-15.0` |
| `2` | `-10.95` | `[-13.20, -8.70]` | `-15.0` | `-6.9` |
| `1` | `-2.85` | `[-5.10, -0.60]` | `-6.9` | 中央拱墙 `-0.6` |
| `-1` | `+2.85` | `[+0.60, +5.10]` | 中央拱墙 `+0.6` | `+6.9` |
| `-2` | `+10.95` | `[+8.70, +13.20]` | `+6.9` | `+15.0` |
| `-3` | `+19.05` | `[+16.80, +21.30]` | `+15.0` | `+23.1` |
| `-4` | `+27.15` | `[+24.90, +29.40]` | `+23.1` | 外墙 `X=+29.4` |

- **地面整体封闭**：站台条板（`mod_l185_platform_strip`）、股道走廊（`mod_l185_track_corridor`）、中央拱墙下地板条（`CentralArcadeFloorStrip`，`X∈[-0.6,+0.6]`、`Z∈[-114,+12]`、顶面 `Y=0`）与南侧站前厅地板（`ConcourseSlab`，`Z∈[12,18]`、顶面 `Y=0`）边对边无缝拼接，严禁留出坠入地基密封层的缝隙。
- **行李/手推车坡道（Barrow Ramps）**：设在西侧空股道 `X = -23.1` 处，供往返上下股道层验证：
  - 4 站台 → 股道层：`z = -104.0`，由 `(x=-24.9, y=0)` 斜降至 `(x=-22.6, y=-1.06)`，宽 `2.2 m`。
  - 股道层 → 3 站台：`z = -110.0`，由 `(x=-23.2, y=-1.06)` 斜升至 `(x=-21.3, y=0)`，宽 `2.2 m`。
  - 碰撞采用与坡面完全重合的 `ConvexPolygonShape3D` 楔形（见 `_add_ramp_wedge_col`）。

### 2.3 中央砖拱廊（每 4 座站台分隔，含三种拱洞形态）

- 中央砖墙范围：`X ∈ [-0.6, +0.6]`，从 `Z = -114` 延伸至 `Z = +6`，南端以砖砌壁柱端帽（`ArcadeEndPilaster` + 石材压顶 `ArcadeEndCapital`）收头，与南侧站前厅贯通。
- 沿纵向每 `12 m` 一跨（共 10 跨，模块中心位于 `z = 0, -12, -24, -36, -48, -60, -72, -84, -96, -108`），拱洞类型严格对应 Wiki 脚注 1（开放拱洞、砌砖封堵拱洞、装门拱洞并存）：

| 模块中心 `z` | 类型 | 预制件 / 碰撞表现 |
| :--- | :--- | :--- |
| `0` | 开放拱 `open` | `mod_l185_arcade_open`，玩家可步行穿过（测试验证 `X` 从 `-3` 穿到 `+2.8`） |
| `-12` | 开放拱 `open` | 可通行 |
| `-24` | 砌砖封堵 `bricked` | `mod_l185_arcade_bricked`，封砖墙阻挡通行（阻挡在 `x ≈ -1.02`） |
| `-36` | 开放拱 `open` | 可通行 |
| `-48` | 开放拱 `open` | 可通行 |
| `-60` | 装门拱 `door` | `mod_l185_arcade_door`，关闭木门 + 碰撞阻挡（阻挡在 `x ≈ -1.02`） |
| `-72` | 开放拱 `open` | 可通行 |
| `-84` | 砌砖封堵 `bricked` | 阻挡通行 |
| `-96` | 开放拱 `open` | 可通行 |
| `-108` | 开放拱 `open` | 可通行 |

- **铁律**：中央拱墙、门扇、壁柱的碰撞必须由装配器/预制件中的实体碰撞盒承担，不能依赖布尔网格自动凹面碰撞（开放拱与封闭拱在物理上必须严格可区分）。

---

## 3. 列车编组与可进入车厢

车厢与机车预制件根节点均放置在 **`Y = -0.915`（轨顶）**。车厢局部坐标与关键尺寸（见 `tools/level185_kit_manifest.json`）：

- 车长 `L = 22.8 m`（节间距 `pitch = 23.3 m`），半宽 `1.37 m`，内壁半宽 `1.27 m`。
- 车厢地板局部高度 `floor_y_local = 1.14` → 世界高度 **`Y = +0.225 m`**（比站台面高 `0.225 m`）。
- 车门局部中心 `door_z_local = [-10.4, +10.4]`，门洞净宽 `1.1 m`（车门滑开至一侧，保持敞开）。
- **上下车门槛坡道（零重叠平齐拼接）**：
  - 碰撞与视觉坡道板覆盖局部 `x ∈ [±1.26, ±1.80]`，内端 `(±1.26, y=1.14)`、外端 `(±1.80, y=0.915)`。
  - 车厢地板碰撞盒宽度严格为 `2.52 m`（覆盖 `x ∈ [-1.26, +1.26]`，顶面 `y=1.14`），与坡道内端**边对边零重叠**（防止坡道穿过地板盒侧壁产生陡角法线卡住玩家）。
- **贯通风挡通道**：端墙留出中央 `0.96 m` 宽开口，相邻两节可进入车厢之间地板碰撞盒各外延 `0.25 m`（`L + 0.50`）在车间缝隙处重叠桥接，风挡折棚与过桥踏板连续无绊脚台阶。
- **家具碰撞**：座椅前沿局部 `x = ±0.77`、桌板区前沿 `x = -0.49`（中央过道净宽 `1.26 m`），家具碰撞由 manifest `furniture_colliders` 驱动，与视觉网格同源生成。
- 车厢内饰包含：侧向长椅 + 白色头枕片、4 人对坐茶色木桌隔间、头顶铝制管条行李架、行李/自行车存放区（双层铝架、带铜扣棕色皮箱、自行车 U 型存放环）、暖色车厢顶灯带与贯通门。

| 编组 / 位置 | 股道中心 `X` | 机车（锁闭驾驶室） | 车厢布置（沿 `-Z` 依次为） | 可进入车厢与登车位置 |
| :--- | :--- | :--- | :--- | :--- |
| **Consist A**（蓝/灰经典列车） | `-6.9` | BR 蓝 Class 55 Deltic `55018`（3 轴转向架，`z = -0.94`） | Mk1 全内饰 1 (`z=-23.20`)、Mk1 全内饰 2 (`z=-46.50`)、Mk1 外观壳 3 (`z=-69.80`) | **Coach 1 与 Coach 2**（靠 1 站台侧 `x ≈ -5.1` 上下车；Coach 1 门世界 `z = -12.80` / `-33.60`，Coach 2 门世界 `z = -36.10` / `-56.90`；两车贯通口在 `z ≈ -34.85`） |
| **Consist B**（蓝灰 HST + Mk3） | `+15.0` | HST 动力车（黄色车头，`z = 0.58`） | Mk3 全内饰 1 (`z=-20.18`)、Mk3 外观壳 ×4 (`z=-43.48, -66.78, -90.08, -113.38`) | **Coach 1**（两侧均可上下，从 `-2` 站台 `x=13.2` 或 `-3` 站台 `x=16.8` 经坡道进入；门世界 `z = -9.78` / `-30.58`） |
| **Consist C**（蓝灰 HST + Mk3） | `+6.9` | HST 动力车（黄色车头，`z = 0.58`） | Mk3 外观壳 ×3 (`z=-20.18, -43.48, -66.78`) | 不可进入（外观完整，车门关闭或封挡碰撞） |
| **远端单机** | `+23.1` | BR 蓝 Deltic（旋转 180°，`z = -96.0`） | 无 | 不可进入（远景地标） |

---

## 4. 翻牌记分牌（Split-Flap Boards）与标识

### 4.1 记分牌布局与数据

- 脚本：`scripts/level185_splitflap.gd`（纯静态数据与格式化工具，`RefCounted`）。
- 规格：**38 列 × 20 行**，每块板显示 20 行站台信息：
  - 正号板 `mod_l185_splitflap_pos`：站台 `1` 至 `20`（升序）；负号板 `mod_l185_splitflap_neg`：站台 `-1` 至 `-20`（降序）。
  - 列布局：`[0..2]` 站台号（3 格）+ `[3]` 空格 + `[4..8]` 到达时间 `HH:MM` + `[9]` 空格 + `[10..31]` 终点站层级名称（22 格）+ `[32]` 空格 + `[33..37]` 发车时间 `HH:MM`。
  - 顶部独立 `Label3D` 标题行显示**当前系统日期与时间**（如 `29 DEC 2026   19:30:37`），由 `scripts/level185_pilot.gd` 每 0.5s 刷新；模拟挂钟指针同样按系统时间实时转动。
  - 列标题（`PLAT  ARR.  DESTINATION  DEP.`）以黄色字体绘入翻牌纹理，翻牌文字为米白/琥珀黄，**纯深色翻牌底（禁用自发光，靠实体光照呈现）**。
  - 贴图分辨率 `4096 × 2048`（由 `tools/bake_level185_signage.gd` 在 GPU `SubViewport` 中绘制）。
- **Wiki 设定忠实细节**：
  - 保留 Wiki 广播故事中的精确发车时刻对应关系：P1 Camp `11:41`、P6 Futuristic Halls `11:22`、P10 The Progressive Decay `11:09`、P17 Subcarrier `11:28`、-10 Dead End `11:49`、-17 To Be At Sea `11:50` 等。
  - 根据 Wiki 故事原文，**刻意省略 "The Endless City"** 目的地条目（不要用其他层级名顶替该规律）。
  - 到达时间包含过去时刻（对应 Wiki 脚注：部分列车早已到达却滞留站台）。
- **6 块悬挂式记分牌位置**（面朝 `+Z` 南侧站前厅方向）：
  - 正号：`BoardPos_Main (-9.6, z=0)`、`BoardPos_Mid (-19.05, z=-36)`、`BoardPos_Far (-9.6, z=-60)`（牌面中心高度约 `y≈6.85`）。
  - 负号：`BoardNeg_Main (+9.6, z=0)`、`BoardNeg_Mid (+19.05, z=-36)`、`BoardNeg_Far (+9.6, z=-60)`。
- **站台与导向标识**：搪瓷站台号牌（`1..4`、`-1..-4`）、`ENTRANCE`、`WAY OUT` 墙牌，以及入口墙钟与双面站台挂钟。预制件中的文字牌面使用预制件根节点自有的 `QuadMesh` / `Label3D` 子节点绑定独立 `.tres`（避免 PackedScene 子节点材质覆盖丢失问题）。

---

## 5. 材质、贴图与命名规范

- **扁平 `l185_` 前缀约定**：为兼容非递归的 `tools/configure_imports.py` 与 `tools/glb_post_import.gd`：
  - 模型：`assets/models/l185_*.glb`（29 个，不嵌贴图，`export_image_format="NONE"`）。
  - 贴图：`assets/textures/l185_*.png`（**105 张 = 16 组 2K PBR + 道砟 AO + 金属 Albedo + 17 张 1024²/4K 标牌底图及衍生法线/粗糙度**，`.import` 统一 BPTC `compress/mode=2`、`mipmaps/generate=true`、法线 `compress/normal_map=1`）。
  - 材质：`materials/mat_l185_*.tres`（**62 个**权威外部材质，路径与数量保持不变，由 `tools/build_level185_materials.gd` 生成）。
  - 自定义 Shader：`shaders/level185_{brick,stone_floor,ballast,skylight_glass,dressed_stone,safety_line,train_livery,window_glass,moquette}.gdshader`（**9 个**，共享 `level185_surface.gdshaderinc` 的 NaN 安全噪声、显式 `textureGrad`、法线重建与掠射角细节衰减；保留原始顺砌砖纹，站台负高度侧墙使用独立受潮基准；严禁 `pow(<=0, y)`）。
  - 预制件：`scenes/level185/modules/mod_l185_*.tscn`（37 个）。
  - Blender 源工程：`source_assets/blender/level185_modular_kit.blend`（与 Level 0 的 `.blend` 完全独立，`source_assets/.gdignore` 阻止引擎导入）。
- **字体合规**：**禁止**将商业/专有 `.ttf` 字体文件复制进仓库；一律使用 Godot `SystemFont`（Consolas / Arial 等系统字体回退）在运行时或烘焙期渲染。
- **后导入钩子 `tools/glb_post_import.gd`**：
  - 按材质槽 `resource_name` 绑定 `res://materials/<name>.tres`（自动剥离 `.001` 后缀）。
  - 除既有的 `ceiling_tbar`、`troffer_diffuser`、`ceiling_hvac`、`floor_ao_` 外，名称包含 `skylight_glass` 或 `window_glass` 的网格节点强制关闭 `cast_shadow`（天窗玻璃与车窗玻璃绝不在阴影图集投下黑影）。

---

## 6. 实时全局光影规则（继承 Forward+ 红线）

- **100% 运行时实时光影**：严禁 `LightmapGI` 与 `SDFGI`。启用 Full-Res `SSIL` + `SSAO` + `Hi-Z SSR` + `AgX` 色调映射 + 高阈值微辉光 + 体积雾（天窗光束感）。
- **主光源**：
  - 天窗直射阳光 `DirectionalLight3D`（`SkylightSun`）：通过天窗铁棂与屋架投射真实格栅阴影（2048 级联阴影），玻璃不挡光但铁棂/桁架投硬阴影。
  - 天光漫射补光 `DirectionalLight3D`（`SkylightDiffuseFill`）：柔和平行补光（无阴影或低能量大角度）配合 `ProceduralSky` 环境环境光，保持双拱深处暖色砖墙层次。
  - 局部 `ReflectionProbe`（`AMBIENT_DISABLED`，使用真实室内反射）辅助钢轨、车门漆与玻璃反射，避免反射出“室外天空”。
- **车厢与站台补光**：车厢内 `OmniLight3D` 全部为非阴影投射（`shadow_enabled = false`，不占 148 槽位置阴影图集），并设置合理的 `omni_range` 与 `distance_fade_begin` / `distance_fade_end`；室内所有光源遵守 `distance_fade_shadow >= distance_fade_begin` 铁律（非阴影灯同样保持淡出参数自洽）。
- **相机与漫游**：复用 L0 第一人称 `Player` 控制器（行走速度 `1.25 m/s`、默认 FOV 66°），不显示 HUD。`scripts/level185_pilot.gd` 仅将当前场景相机的 `far` 扩展到 `165 m` 以覆盖 130 m 长站台视距（不修改 `player.tscn` 本身，不影响 Level 0）。

---

## 7. 全流程重建与验收命令（Windows PowerShell）

> 当前机器 Godot 不在 `PATH` 时位于 `$env:GODOT_EXE`（`F:\SteamLibrary\steamapps\common\Godot Engine\godot.windows.opt.tools.64.exe`）；Blender 位于 `F:\SteamLibrary\steamapps\common\Blender\blender.exe`；Blender 内嵌 Python（含 `numpy` 与 `OpenImageIO`，无 `Pillow`）位于 `F:\SteamLibrary\steamapps\common\Blender\5.3\python\bin\python.exe`。
> `tools/configure_imports.py` 仅依赖标准库 `os`/`re`，可用 Blender Python 运行（系统商店的 `python` 占位 stub 不可用）。
> 若直接管道调用 `& $godot ...` 丢退出码或丢输出，请用 `System.Diagnostics.Process` 重定向 `StandardOutput` / `StandardError` 并 `ReadToEndAsync()` 捕获。

### 7.1 Level 185 完整重建顺序

```powershell
$g = $env:GODOT_EXE
if (-not $g) { $g = 'F:\SteamLibrary\steamapps\common\Godot Engine\godot.windows.opt.tools.64.exe' }
$blender = 'F:\SteamLibrary\steamapps\common\Blender\blender.exe'
$bpy = 'F:\SteamLibrary\steamapps\common\Blender\5.3\python\bin\python.exe'

# 1. GPU 烘焙标牌与翻牌板 albedo 底图（必须非 headless 真窗口 GPU SubViewport，使用成员变量 _mono 的 SystemFont）
& $g --path . --resolution 128x128 --script res://tools/bake_level185_signage.gd

# 2. 生成/衍生全部 l185_* PBR albedo / normal / roughness PNG（Blender Python: numpy + OpenImageIO）
& $bpy tools/generate_level185_textures.py

# 3. Blender 建模并导出 29 个 l185_*.glb + .blend + level185_kit_manifest.json（绝不动 L0 资产）
& $blender --background --factory-startup --python-exit-code 1 --python tools/build_level185_kit.py

# 4. Godot 无头导入 -> 导入参数合规对齐 -> 强制刷新后导入材质绑定
& $g --headless --import --path .
& $bpy tools/configure_imports.py

# 若 .tres 材质引用或贴图槽变更而后导入未自动重跑，先删缓存再重导（保留 .import 与 UID 不变）：
# Remove-Item .godot/imported/l185_*.glb-* -Force
# & $g --headless --import --path .

# 5. 生成权威材质 .tres、预制件与试点主场景
& $g --headless --path . --script res://tools/build_level185_materials.gd
& $g --headless --path . --script res://tools/build_level185_kit.gd
& $g --headless --path . --script res://tools/assemble_level185_pilot.gd
```

> 提示：`.tres` 修改无需重导 GLB 即自动生效；仅当 GLB 内容哈希变化或 `.godot/imported/l185_*` 被清理时才需重导。不要在预制件里对 GLB 子网格调用 `set_surface_override_material`（释放时易触发 `material_get_instance_shader_parameters` 空引用），改用材质槽原生 `.tres` 或自有 `QuadMesh`/`Label3D` 节点。

### 7.2 强制验收测试

```powershell
$g = $env:GODOT_EXE
if (-not $g) { $g = 'F:\SteamLibrary\steamapps\common\Godot Engine\godot.windows.opt.tools.64.exe' }
$bpy = 'F:\SteamLibrary\steamapps\common\Blender\5.3\python\bin\python.exe'

# 导入合规检查（应输出 updated 0 texture imports, 0 model imports）
& $bpy tools/configure_imports.py

# Level 185 GPU + 物理全流程测试（D3D12，18 项断言 + 336 帧多角度防黑屏扫描，须 Exit=0 且 engine_error_count=0）
& $g --path . --resolution 1280x720 --script res://tests/level185_pilot.gd

# Level 0 原有 1152 帧 D3D12 流式防黑屏回归（验证 L0 零回归）
& $g --path . --resolution 640x360 --script res://tests/level0_streaming.gd

# 三场景无头零报错启动自检（默认 = L185，另两个显式指定 L0）
& $g --headless --path . --quit-after 30
& $g --headless --path . --quit-after 30 res://scenes/main/level0_infinite.tscn
& $g --headless --path . --quit-after 30 res://scenes/main/room0_archive.tscn
```

`tests/level185_pilot.gd` 的 18 项覆盖内容：默认主场景检查、相机 far 扩展、336 帧多角度防黑屏与零引擎报错、出生点落地、沿 1 站台直行 20m+、穿越 `z=0` 开放砖拱、`z=-24` 砌砖拱阻挡、`z=-60` 木门拱阻挡、机车驾驶室锁死、经坡道登上 Coach 1 至地板 `Y≈0.225`、沿过道穿过贯通风挡进入 Coach 2、从对侧车门坡道下站到 2 站台、手推车坡道下至股道层与爬回 3 站台闭环、南侧主入口门阻挡、无 L0 世界并发加载。

**物理遍历测试步速预算提示**：玩家默认步速 `1.25 m/s`（60Hz 物理帧下每米约 48 帧），测试脚本中的 `_walk_to` `max_frames` 必须按 `距离 × 60 / 1.25` 再留 40% 余量设置，避免把正常行走误判为被墙卡住。

---

## 8. 本项目已踩过的 Blender / Godot 陷阱（禁止复现）

1. **`bmesh.ops.recalc_face_normals` 严禁用于非焊接孤岛网格**：
   `Builder.poly` 为每个多边形独立 `verts.new`（不共享顶点），用于 `bmesh.ops.recalc_face_normals` 时 Blender 会把每个孤立碎片当作独立闭合小岛按“相对局部原点朝向”翻转法线（端墙木门大面因此法线变成 `+Z`，从大厅看被背面剔除直接看穿到天空！）。`sanitize_existing_object` 只能 `bm.normal_update()`；只有 `extrude_profile_mesh` 这种共享顶点的封闭棱柱才能用 `recalc_face_normals`。若遇到“材质改成 UNshaded 纯红也盖不住某块面”，第一反应是用射线/法线检查是否被背面剔除看穿了。
2. **`Builder.box(bevel > 0)` 的坐标映射**：
   `Builder` 接口使用 Godot 坐标 `(x, y, z)`，内部在 Blender 中建模时用 `to_b = (x, -z, y)` 与 `from_b = (x, z, -y)` 互转（右手系旋转，行列式 `+1`）。倒角分支在 Blender 建 `Cube` 时尺寸必须是 `(sx, sz, sy)`，顶点与法线必须经 `from_b()` 转换后再平移中心，并遵守 `skip_dirs` / `face_mats`，否则长宽高 Y/Z 互换（门扇变横片、座椅垫竖成高墙、行李架变立板）。
3. **Godot `SystemFont` 在 `_draw` 闭包中临时创建会渲染成豆腐块**：必须在节点/脚本**成员变量**（如 `_mono`）中预先创建并持有引用，再在绘制回调里使用。
4. **`roughness/mode=2` 是“粗糙度贴图（跳过 sRGB 转换）”**（不是从法线重算，后者是 `1`）；`configure_imports.py` 为成对 `*_roughness.png` 设置该值属于正常合规配置，不要误改 Level 0 的导入规则。

---

## 9. 许可与署名（Creative Commons Attribution）

- **Level 185 概念、层级设定、站台/目的地名称表与故事时刻线索**：
  - 来源：**[Level 185](https://backrooms-wiki.wikidot.com/level-185)** — *The Next Train to Depart From Platform _____*，作者 **Greggita Mahayfaio**（wiki 用户名 Boring Talking），来自 **The Backrooms Wiki**（`backrooms-wiki.wikidot.com`）。
  - 许可：**[Creative Commons Attribution-ShareAlike 3.0 License (CC BY-SA 3.0)](https://creativecommons.org/licenses/by-sa/3.0/)**。本项目中的 Level 185 衍生文字、目的地名称数据及设定性描述在相同许可（CC BY-SA 3.0）下共享。
- **视觉参考照片（仅作外观参考，未复制任何照片像素到贴图）**：Wikidot 页面引用的国王十字车站历史照片，署名为 **Michael Wood**、**philstephenrichards**、**Aubrey Dale**，许可 **CC BY-SA 2.0**。
- **本项目资产原创性声明**：全部 3D 网格（`l185_*.glb`）由本项目 `tools/build_level185_kit.py` 程序化生成；全部贴图（`l185_*.png`）由 `tools/generate_level185_textures.py` 程序化合成及 `tools/bake_level185_signage.gd` 用系统字体排版生成；未打包任何第三方专有字体文件或受限制的图片素材。
