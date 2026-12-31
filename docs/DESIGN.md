# BiliDrop 设计系统（项目设计 tokens）

本项目的网页界面参考了 [VoltAgent/awesome-design-md](https://github.com/VoltAgent/awesome-design-md) 中 `figma` 的设计分析（来源：`design-md/figma/DESIGN.md`，通过 jsDelivr 获取于 2026-12-31）。品牌名、文案、图标与插画全部为本项目原创，不复制任何品牌素材。

## 视觉气质

以黑、白、极细边框组成的编辑设计框架，搭配超大字号标题、胶囊形按钮与大块粉彩色面。网页主画布保持纯白；淡紫、奶油、薄荷、蜜桃、珊瑚等色块只用在完整的叙事单元中，像贴纸一样贴在大白纸上。界面不依赖渐变和大阴影，层级由字重、字号和色面建立。

三条规则：
1. 主要行动按钮用黑色胶囊，页面最多只保留一个主要黑色按钮。
2. 大色面只出现在完整的容器上（如淡紫主视觉块、深蓝日志块），中间回到白色画布。
3. 字体用轻到重的字重差建立层级，说明文字不用浅灰小字，避免低对比。

## 色彩 tokens

| 角色 | 值 | 用途 |
|---|---|---|
| canvas | `#ffffff` | 画布与卡片表面 |
| ink | `#000000` | 标题、正文、主按钮表面 |
| inverse-ink | `#ffffff` | 深色表面文字 |
| hairline | `#e6e6e6` | 卡片、输入框边框 |
| hairline-soft | `#f1f1f1` | 分隔线 |
| surface-soft | `#f7f7f5` | 次级按钮、图标底、进度轨道 |
| block-lime | `#dceeb1` | 成功色块、强调贴纸 |
| block-lilac | `#c5b0f4` | 主视觉插画大色块 |
| block-cream | `#f4ecd6` | 插画与提示块 |
| block-pink | `#efd4d4` | 插画辅助色 |
| block-mint | `#c8e6cd` | 插画辅助色与成功提示 |
| block-coral | `#f3c9b6` | 插画辅助色 |
| block-navy | `#1f1d3d` | 日志终端块 |
| accent-magenta | `#ff3d8b` | 极少量强调：贴纸、进度、进行中状态 |
| danger | `#b42318` | 错误文字（白底对比度约 6.6:1） |

## 字体与层级

无外部字体依赖。显示字使用系统 `Segoe UI Variable Display` / `Segoe UI` / `Microsoft YaHei UI` 回退栈；中文粗体由 Microsoft YaHei UI 渲染；等宽标签与编号使用 `Bahnschrift` / `Cascadia Mono` / `Consolas` 回退。

| 角色 | 字号 / 字重 / 行高 | 用途 |
|---|---|---|
| display | 56–64px / 700–800 / 1.06，字距 -2px | 首屏标题（中文用 700） |
| headline | 24px / 700 / 1.3 | 卡片标题 |
| card-title | 16px / 700 / 1.45 | 预览标题、表单分组 |
| body | 15px / 400 / 1.6 | 正文与输入 |
| body-sm | 13px / 400 / 1.55 | 辅助说明 |
| eyebrow | 12px / 600 / 1.2，字距 2px，大写等宽 | 分类标签 |

## 形状与组件

- 圆角：`8px` 小控件、`16px` 输入框、`24px` 卡片、`32px` 主视觉块、`999px` 胶囊按钮。
- 主按钮：`--ink` 背景、白字、全胶囊、最小高度 52px；hover 变为 `--block-navy`，press 轻微缩放；disabled 使用 `#6b6b6b` 并明确 `disabled` 属性。
- 次按钮：白色背景、细边框或浅色底，胶囊形。
- 输入框：白底、1px `--hairline`、圆角 16px、高度 ≥52px；聚焦用 2px 黑色 ring + 外围淡紫光晕。
- 色块：主视觉块 `block-lilac`，圆角 32px；日志块 `block-navy`，圆角 16px。
- 动效：入场 stagger 420ms，hover 150ms，进度条宽度 300ms；全部在 `prefers-reduced-motion` 下关闭。

## 布局与响应

- 内容最大宽度 1200px，桌面左右留白 32–48px。
- 桌面：左列表单（约 55%），右列主视觉与识别卡（约 45%）；顶部细黑滚动字幕条作为节奏分隔；底部全宽下载动态面板。
- ≤ 980px：单列，表单先行，插画与识别卡随后并排；≤ 720px：全部单列，按钮全宽。
- 不使用移动端底部导航；所有图标为同一套线性 SVG 图标（1.8px 描边、圆头圆角）或原创插画。

## 原创插画

主视觉是一个带天线、有表情的复古电视小人“小收同学”：奶油色机身、白色屏幕里一支下载箭头、两只小脚、腮红，周围漂浮着 VHS 录像带、贴纸、星星与云朵。全部在 `web/index.html` 中以内联 SVG 绘制，配色只取上面的色块与 accent-magenta。CSS 动效让它轻轻漂浮、眨眼、星星闪烁；`prefers-reduced-motion: reduce` 时全部静止。

## 应用图标

`assets/bilidrop-icon.svg` 是同一角色的头像化版本：淡紫圆角底板 + 奶油色小电视 + 粉色下载托盘，删去录像带、云朵等背景元素并加粗轮廓，保证 16–32px 仍能辨认。图标只用四种主色（淡紫 `block-lilac`、奶油 `block-cream`、亮粉 `accent-magenta`、薄荷 `block-mint`）加黑白，不使用渐变。

- 矢量源：`assets/bilidrop-icon.svg`（同步为 `web/favicon.svg`）
- 透明母版：`assets/icon-master.png`（1024px）
- 成品：`assets/bilidrop.ico`（16/24/32/48/64/128/256 共 7 帧，嵌入 `BiliDrop.exe`）、`assets/bilidrop-icon.png`（512px）
- 多尺度/深浅背景质检图：`assets/icon-preview.png`
- 重新生成：`python assets/build_icon.py`（仅构建时使用 Pillow）
