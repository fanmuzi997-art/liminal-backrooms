# 项目定位、世界观与美学规范

本文件定义项目的视觉基线、世界观忠实度、美学红线与第一人称漫游体验标准。

---

## 1. 核心技术栈与主场景结构

- **引擎与工具链**：**Godot 4.8+（Forward+ / D3D12 / Jolt Physics）** + **Blender 5.x（`.blend` → glTF 2.0 `.glb`）** + **Python 3（NumPy / Pillow）** 离线 PBR 贴图工具链。
- **场景入口**（多场景**完全独立加载**，无任何跨层级传送门或切场景耦合）：
  - **当前默认主场景**：`scenes/main/level185_pilot.tscn`（Level 185 试点区：维多利亚双拱车站 4+4 站台、天窗主采光、20×2 翻牌记分牌、可进入静态英铁蓝灰列车车厢，详见 [level-185-pilot.md](level-185-pilot.md)）。
  - **保留的 Level 0 独立主场景**：`scenes/main/level0_infinite.tscn`（无限 3D 多楼层流式 Level 0，出生点精准致敬经典 `OGLevel0.jpg` 构图并向四面八方与上下楼层无缝延展）。
  - **Level 0 归档样板**：`scenes/main/room0_archive.tscn`（保留原单房间光影基线验证场景）。
- **世界观与扩展基准**：[The Backrooms Wiki — Normal Levels (Cluster I)](https://backrooms-wiki.wikidot.com/normal-levels-i)
  - 完整复现 [Level 0 — "Threshold" / "The Lobby"](https://backrooms-wiki.wikidot.com/level-0) 的核心基础视觉（暂不含 `Arches`、`Pillars`、`Holes`、`Blackout Zones`、`Red Rooms` 等 5 类结构变体与子层级）。
  - 新增复现 [Level 185 — "The Next Train to Depart From Platform _____"](https://backrooms-wiki.wikidot.com/level-185) 的前段试点区域（CC BY-SA 3.0，Greggita Mahayfaio）；仅作独立静态试点，列车静止、机车驾驶室锁闭、不实现跨层级乘车旅行。
  - 代码中已预留 `ZoneType` 扩展钩子（见 `scripts/level0_world.gd`），Level 0 流式架构与资产不受 Level 185 独立目录与 `l185_` 前缀资产影响。

---

## 2. 画质与美学铁律

- **Unreal Engine 级写实直出**：追求 UE5 ArchViz / 真实摄影级 PBR 光影（`AgX` 电影级色调映射、真实物理尺度、克制远景光学景深与高阈值微辉光）。
- **严禁廉价恐怖修饰**：**禁止**叠加 VHS/CRT 扫描线、强色差、胶片颗粒滤镜，**禁止**堆砌血迹、涂鸦、廉价杂物或暗影实体来掩盖材质、构图与布光瑕疵。
- **克制的阈限空间感（Liminal Space）**：通过异常空旷却严谨的商业建筑秩序、微妙的潮湿老化痕迹（地毯湿润反光斑块、墙脚毛细受潮、局部泛黄/微错位矿棉板）及真实冷暖明暗空间节奏营造压迫感。

---

## 3. Level 0 OG 视觉语言清单

以原图 `OGLevel0.jpg` 与 Wiki 描述为唯一权威视觉参考：

| 维度 | 规范要求 |
| :--- | :--- |
| **壁纸家族（4 款 OG 混合）** | 箭头花纹（`arrow`）、错落微点（`dots`）、细竖条纹（`stripes`）、素面泛黄乙烯基/石膏板（`plain`）；出生点精确复现 `OGLevel0.jpg` 分区，程序化区块每块以 2–3 款连贯混搭形成真实墙面反差 |
| **墙体与踢脚线语言** | 混合使用：① 墙面直插地毯 + 离地 `20.5–25.5cm` 黄褐色倒角木质防撞条（`bumper`）；② 淡米白哑光商业踢脚线（`corridor`）；③ 略矮于吊顶的 `2.56m` 商业零售隔断（`dropped`）；④ 纯净直插地毯无防撞条墙面（`clean`，用于出生点右侧经典单插座箭头墙） |
| **商业吊顶与灯盘** | 平齐哑光米白细金属 T 型龙骨（`22mm` 宽、`2.5mm` 凸缘，低金属度 `0.0` / 高粗糙度 `0.86` 防金属黑边）、暖米白微针孔矿棉板、嵌入式 `2×4ft` 奶白双管荧光灯盘（含正常/老化泛黄/熄灭三态，约 `4%` 真实镇流器微频闪）、3D 四向百叶方形 HVAC 风口、少量微倾/水渍板 |
| **潮湿地毯** | 棕褐色短绒商业环绒地毯（Berber carpet），无摩尔纹，通过双互质旋转无缝噪声掩码驱动大尺度潮湿斑块与区域磨损色差 |
| **克制细节与罕见异象** | 极少量象牙白双孔墙插（`wall_outlet`）；极罕见（约 `1.8%` 非出生区块）克制的“闪烁出口墙”微抖动表面异象（`mat_wallpaper_flicker`，无霓虹特效） |

---

## 4. 极简第一人称漫游体验

- **零界面纯净漫游**：默认无 HUD、无准星、无调试面板；音频与交互仅在明确需求时按需引入。
- **相机与操控基线**（见 `scenes/player/player.tscn`、`scripts/player_controller.gd`）：
  - 35mm 等效视角 `fov = 66°`，`near = 0.04m`，`far = 80m`，眼高 `1.62m`；
  - 极克制远景光学景深（`dof_blur_far_distance = 15.0m`、`transition = 12.0m`、`amount = 0.018`）；
  - `WASD` 平滑加减速漫步（默认 `1.25 m/s`，`Shift` 快步 `2.25 m/s`）、指数阻尼鼠标视角、微弱呼吸起伏与步频联动微摆；
  - 楼梯丝滑攀爬参数：`floor_max_angle = 45°`、`floor_snap_length = 0.28`、`floor_constant_speed = true`、`floor_stop_on_slope = true`。
