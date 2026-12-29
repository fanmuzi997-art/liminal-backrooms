# Godot + Blender + Python 统一资产管线与导入规约

本文件定义项目目录职责边界、Blender 建模导出参数、Godot `.glb.import` / `.png.import` 强制配置及抗摩尔纹规则。

---

## 1. 目录职责边界与当前资产规模

| 目录 / 文件 | 职责与约定 | 当前规模 |
| :--- | :--- | :--- |
| `source_assets/blender/*.blend` | Blender 5.x 可编辑源工程（`level0_modular_kit.blend` 与 Level 185 独立的 `level185_modular_kit.blend`；`source_assets/.gdignore` 阻止 Godot 后台重复导入 `.blend`） | 2 源工程 |
| `assets/models/*.glb` | **唯一**引擎 3D 模型交换格式（glTF 2.0 二进制）；Level 185 资产统一平铺 `l185_` 前缀，与 Level 0 严格隔离 | 62 个 `.glb`（L0 33 + L185 29） |
| `assets/textures/*.png` | 独立通道 PBR 贴图（sRGB Albedo、OpenGL `+Y` Normal、Linear Roughness）及墙脚接触遮蔽贴图；L185 资产统一 `l185_` 前缀 | 159 张 `.png`（L0 54 + L185 105，含 L185 2K 道砟 AO 与金属 Albedo） |
| `shaders/*.gdshader` & `materials/mat_*.tres` | Godot 世界空间自定义着色器与外部权威材质库；L185 为 `level185_*.gdshader`（含共享 `.gdshaderinc`）与 `mat_l185_*.tres` | 19 着色器（6+9+4 include）/ 89 材质（27+62） |
| `scenes/modules/mod_*.tscn` & `scenes/level185/modules/` | 自包含模块化预制件（实例化 `.glb` + 碰撞体 + 光源；L185 独立放 `scenes/level185/modules/mod_l185_*.tscn`） | 32 + 37 = 69 个预制件 |
| `scenes/main/` & `scenes/player/` | 默认主场景（`level185_pilot.tscn`）、保留的 Level 0 场景（`level0_infinite.tscn`、`room0_archive.tscn`）与第一人称角色 | 3 场景 + 角色 |
| `scripts/` | L0 流式世界与角色控制器（`level0_world.gd`、`player_controller.gd`）；L185 运行控制与翻牌数据（`level185_pilot.gd`、`level185_splitflap.gd`） | 4 核心脚本 |
| `tools/` | 离线贴图生成、Blender 建模/导出、导入合规检查、后导入钩子与场景装配脚本（L185 工具均带 `level185` 标识） | 全套工具脚本 |

---

## 2. Blender 建模与 glTF 2.0 导出硬规约

1. **单位与集合**：场景单位保持 `METRIC`、`scale_length = 1.0`（`1 unit = 1m`），待导出对象统一置于 `ExportKit` 集合。
2. **材质槽严格对齐 Godot 材质库**：所有网格材质槽命名必须与 `materials/mat_<name>.tres` 严格一致：
   - 墙面/装饰：`mat_wallpaper`、`mat_wallpaper_{arrow,dots,stripes,plain}[_base]`、`mat_baseboard`、`mat_baseboard_pale`、`mat_bumper_rail`、`mat_outlet`、`mat_handrail`
   - 地面/吊顶/灯具：`mat_carpet`、`mat_tbar`、`mat_ceiling_tile`、`mat_hvac_vent`、`mat_troffer_{lit,aged,unlit}`、`mat_plenum_black`
   - 墙脚接触阴影裙边：`mat_floor_ao_{wall,endcap,corner16,pillar}`
3. **glTF 导出固定参数**（见 `tools/build_blender_kit.py`、`tools/export_blender_to_glb.py`）：
   - `export_format="GLB"`、`export_yup=True`、`export_apply=True`
   - `export_normals=True`、`export_tangents=True`
   - `export_materials="EXPORT"`、`export_image_format="NONE"`（保留材质槽名，绝不将 2K 贴图重复打包进每个 `.glb`）

---

## 3. Godot 模型导入后处理规约（`.glb.import`）

- **绑定后导入脚本**：所有模型 `.glb.import` 必须绑定 **`import_script/path="res://tools/glb_post_import.gd"`**，在导入期自动执行：
  1. 将 `mat_*` 材质槽统一覆写为外部权威材质 `res://materials/<name>.tres`；
  2. 为常规建筑网格设为 `GI_MODE_STATIC`；
  3. 对 `ceiling_tbar`、`troffer_diffuser`、`ceiling_hvac`、`floor_ao_` 以及 L185 玻璃节点 `skylight_glass`、`window_glass` 自动关闭阴影投射（`SHADOW_CASTING_SETTING_OFF`）；
  4. 对 `floor_ao_` 额外设置 `gi_mode = GI_MODE_DISABLED` 以免干扰间接光。
- **严禁自动减面**：所有建筑模块 `.glb.import` 必须保持 **`meshes/generate_lods=false`** 与 **`meshes/create_shadow_meshes=false`**，防止减面破坏 `8×8` 防漏光细分拓扑。

---

## 4. 贴图导入合规与抗摩尔纹铁律（`.png.import`）

- **统一合规检查工具**：新增或重新导入任意 `.png` / `.glb` 后，必须运行 `python tools/configure_imports.py` 自动校验并修复全部 `.import` 参数，再执行 `godot --headless --import --path .`。
- **3D 贴图强制参数**：
  - 全部 3D PBR 与接触阴影贴图开启 `mipmaps/generate=true`、`compress/mode=2`（VRAM 压缩）、`compress/high_quality=true`；
  - 法线贴图（`*_normal.png`）开启 `compress/normal_map=1`；
  - 粗糙度贴图（`*_roughness.png`）存在对应法线图时，按项目统一规则配置 `roughness/mode=2` + `roughness/src_normal="res://assets/textures/<prefix>_normal.png"`（注：Godot 4.8 中 `mode=2` 表示线性粗糙度贴图模式、跳过 sRGB 转换并保留贴图本身粗糙度值；`src_normal` 仅作关联记录，不会覆盖粗糙度像素）。
- **高频织物抗摩尔纹**：地面地毯等大面积高频表面**禁止**使用高对比度严格周期光栅纹理；片元 Shader（`shaders/level0_carpet.gdshader`）须结合视距、掠射角与 `dFdx/dFdy` 像素足迹施加柔和 Mip 偏置、平滑衰减法线并补偿微粗糙度，彻底杜绝行走时的摩尔纹闪烁。
