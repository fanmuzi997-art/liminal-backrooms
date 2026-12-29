# 通用重建命令、实机排查与变更验收清单

本文件汇总完整资产重建流水线、Windows PowerShell 执行说明、以及每次变更提交前的强制验收项。

---

## 1. 环境前提与 Shell 约定

- 目标环境已安装 **Godot 4.8+**（`godot`）、**Blender 5.x+**（`blender`）与 **Python 3**（含 `numpy`、`pillow`）并加入 `PATH`。
- **Windows PowerShell 5.1 提示**：不支持 `&&` / `||` 链接命令，批量串联请用 `;` 并检查 `$LASTEXITCODE`；若系统默认 `python` 缺少 `numpy`/`pillow`，请显式调用已安装依赖的 Python 可执行文件路径。

---

## 2. 标准全流程重建命令（在仓库根目录执行）

```powershell
# 1. 重新生成 2K 无缝 PBR 贴图、有机潮湿掩码与墙脚接触遮蔽贴图
python tools/generate_pbr_textures.py

# 2. 从代码重建 Blender 源工程并批量导出全部 33 个 .glb
blender --background --python tools/build_blender_kit.py

# 3. 若在 Blender 手动编辑了 source_assets/blender/level0_modular_kit.blend，仅批量重导出 .glb
blender --background source_assets/blender/level0_modular_kit.blend --python tools/export_blender_to_glb.py

# 4. Godot 无头首次导入 -> 对齐全部 .png/.glb 导入合规参数 -> 二次无头重导生效
godot --headless --import --path .
python tools/configure_imports.py
godot --headless --import --path .

# 5. 重建全部 32 个模块化预制件 + 装配无限主场景与 Room 0 归档场景
godot --headless --path . --script res://tools/build_modular_kit.gd
godot --headless --path . --script res://tools/assemble_level0_infinite.gd
godot --headless --path . --script res://tools/assemble_level0_room.gd

# 6. 无头多场景零报错启动自检（默认主入口现为 L185，另两个显式指定 L0）
godot --headless --path . --quit-after 2
godot --headless --path . --quit-after 2 res://scenes/main/level0_infinite.tscn
godot --headless --path . --quit-after 2 res://scenes/main/room0_archive.tscn

# 7. 启动实机交互漫游（默认进入 Level 185）
godot --path .
```

> **提示**：如仅修改了 L0 脚本或 Shader，直接跳至第 6/7 步；如修改了 L0 灯具或模块预制件参数，仅需重跑 `build_modular_kit.gd`（如有调整环境参数再跑 `assemble_level0_infinite.gd`）。上述第 1–5 步只针对 Level 0，不会触碰或重建 Level 185 资产。

### 2.1 Level 185 试点区独立重建流程（不触碰任何 Level 0 资产）

Level 185 的贴图、模型、材质、预制件与场景全部由 `l185` 专用脚本生成，与上方 L0 流程解耦。完整命令、Blender 内嵌 Python（`numpy` + `OpenImageIO`）路径、清除 `.godot/imported/l185_*.glb-*` 强制刷新后导入绑定的方法，见 [level-185-pilot.md](level-185-pilot.md) 第 7 节。简版顺序：

```powershell
$g = $env:GODOT_EXE
if (-not $g) { $g = 'F:\SteamLibrary\steamapps\common\Godot Engine\godot.windows.opt.tools.64.exe' }
$blender = 'F:\SteamLibrary\steamapps\common\Blender\blender.exe'
$bpy = 'F:\SteamLibrary\steamapps\common\Blender\5.3\python\bin\python.exe'

& $g --path . --resolution 128x128 --script res://tools/bake_level185_signage.gd   # 必须真 GPU 非 headless
& $bpy tools/generate_level185_textures.py
& $blender --background --factory-startup --python-exit-code 1 --python tools/build_level185_kit.py
& $g --headless --import --path .
& $bpy tools/configure_imports.py
& $g --headless --path . --script res://tools/build_level185_materials.gd
& $g --headless --path . --script res://tools/build_level185_kit.gd
& $g --headless --path . --script res://tools/assemble_level185_pilot.gd
```

---

## 3. 常见渲染/流式回归速查表

| 症状 | 首选排查点 |
| :--- | :--- |
| 抬头或转一圈阴影才出现 / 暗室突然变平亮 | 检查 `project.godot` 148 槽阴影图集配置、视锥相交阴影灯数是否超上限、`level0_world.gd` 是否关闭了隐藏 `fy ± 1` 楼层灯光、以及 `distance_fade_shadow >= distance_fade_begin` |
| 移动视角到某些角度瞬间全屏黑屏 | 检查控制台是否先报 D3D12 `RESOURCES descriptor heap` 耗尽、再报 `set (1)` 未绑定。核对 `max_resource_descriptors=524288` 并重启游戏进程。若无此报错，检查自定义 Shader 中的 `pow(<=0, y)` 和 NaN |
| 低头俯看墙脚阴影消失、抬头才变黑 | 确认 OG 墙体/端头/转角/柱预制件均已挂接 `FloorContactAO`（`blend_mul + fog_disabled`），且 `SSAO` 未拉到过高值 |
| 远端灯盘亮白但下方走廊全黑 | 检查是否出现未错位的超长直通道（`_get_border_*_solid` 奇偶互斥）或 `AreaLight3D` `distance_fade_begin` 小于最大直线视距 |
| 深入迷宫后新墙体穿模 | 检查控制台 Jolt `max_bodies` 是否触发上限（须 `≥ 32768`）及 `ACTIVE_RADIUS_ADJ_FLOOR` 是否过大 |

### Windows D3D12 黑屏回归

`godot --path . --resolution 640x360 --script res://tests/level0_streaming.gd`

用真实显卡连续跨越 96 个区块并旋转视角，逐帧检查 1,152 帧（内部显式加载 `level0_infinite.tscn`，不受默认主场景切换影响）。出现引擎错误、空图像或整帧纯黑时返回 1。无 D3D12 设备或使用 `--headless` 时返回 2。此测试会直接移动相机，碰撞和步行体验仍需在漫游中检查。

### Level 185 物理遍历与多角度防黑屏测试

`godot --path . --resolution 1280x720 --script res://tests/level185_pilot.gd`（需要真实 D3D12 窗口，不能加 `--headless`）

检查 336 帧多角度渲染无黑屏与零引擎错误，并用真实 `CharacterBody3D` 物理模拟验证：出生落地、站台长距离行走、开放砖拱通行、砌砖拱/木门拱阻挡、机车驾驶室锁死、上下车门槛坡道登车、车厢过道与贯通风挡穿行至相邻车厢再下车回站台、股道手推车坡道上下闭环、主入口门封闭与无 L0 场景串载。全部通过时输出 `passes=18 failures=0` 并返回 0。

---

## 4. 变更验收清单（提交前必查）

- [ ] `tools/configure_imports.py` 输出 **0 项未合规导入**（全部 `.glb` 绑定 `glb_post_import.gd`、关闭建筑 LOD；全部 3D 贴图开启 Mipmap、BPTC 与正确的法线/粗糙度设置）。
- [ ] 三个主场景均无头零报错启动：默认（`level185_pilot.tscn`）、显式 `res://scenes/main/level0_infinite.tscn`、显式 `res://scenes/main/room0_archive.tscn` 均零资源缺失、零脚本与着色器报错。
- [ ] 若改动涉及 Level 185 或共享导入/后处理/相机管线：`tests/level185_pilot.gd` 18 项全部 PASS 且 `engine_error_count=0`，且 `tests/level0_streaming.gd` 1,152 帧回归通过。
- [ ] 若改动涉及跨文件文本编辑：确认新文件为无 BOM UTF-8（不要把 GBK 误解码产生的 `鈥?` 等乱码写入注释或 Label 文本）。
- [ ] 实机检查（RTX / Forward+）：
  - [ ] **隔断 T 型墙角、墙顶与跨楼层无任何漏光**，单色墙面无水平条带或斜向自阴影波纹；
  - [ ] **低头（`-45°`）、平视、抬头及原地 360° 旋转**：墙脚接触阴影与投射阴影均稳定无跳变；
  - [ ] **跨多区块与楼梯跨层漫游**：零黑屏、零 D3D12/Jolt 报错、远端无“亮灯黑走廊”、低掠射角行走地毯无摩尔纹闪烁。
- [ ] 工作区整洁：不提交 `.godot/`、`__pycache__/`、`*.blend1` / `*.blend2` 等临时产物；临时诊断脚本与截图放至外部 scratch 目录，不污染仓库。
