# BiliDrop · B站视频下载器

把 B 站链接变成一支保存在本机的 MP4。默认入口是单文件 **`BiliDrop.exe`**：双击即用，**不需要安装 Python**；内置本地网页工作台、原创电视小人图标、Web 资源与 yt-dlp 下载内核。

**下载最新版：** [GitHub Releases · BiliDrop](https://github.com/cxv117793-blip/BiliDrop/releases/latest)

> 仅用于个人学习与已获授权的内容。程序不绕过 DRM、付费墙或平台访问限制。

![BiliDrop 应用图标](assets/bilidrop-icon.png)

![BiliDrop 网页版主界面](screenshots/网页版主界面.png)

## 直接使用（Windows）

1. 从 [GitHub Releases](https://github.com/cxv117793-blip/BiliDrop/releases/latest) 下载 `BiliDrop.exe`（也可以直接运行仓库里的 [BiliDrop.exe](BiliDrop.exe)，或双击 [启动下载器.bat](启动下载器.bat)）。程序会启动只监听 `127.0.0.1` 的本地服务，并优先用 **Edge 应用窗口**打开界面；没有 Edge 时退回系统默认浏览器。
2. 把 B 站链接粘贴到「视频链接」输入框，也可以粘贴整段分享文案、`b23.tv` 短链、`BV号` 或 `av号`。输入合法链接后，右侧「视频预览」会自动显示封面、标题、UP 主和时长。
3. 「保存到」默认是 **exe 同级目录的 `downloads` 文件夹**，可手动修改或点「选择文件夹」。如果 exe 放在不可写目录（例如 `Program Files`），会自动改用 `用户目录\Downloads\BiliDrop`。
4. 点击「开始下载」。页面会自动滚到「下载动态」，显示百分比、速度、剩余时间和已接收大小。
5. 完成后点「打开文件夹」；也可以随时取消、失败后重试，或在运行日志里查看 yt-dlp 的原始输出。

默认只下载链接对应的单个视频。合集或多 P 视频请打开「合集 / 多P 全部下载」开关。需要登录或更高画质时，展开「高级设置（Cookie）」，选择你自己账号导出的 Netscape 格式 `cookies.txt`。

> **FFmpeg 未内置**：exe 不包含 80MB+ 的 FFmpeg。本机已安装 `ffmpeg` 时会自动调用，把最佳画质视频与音频合成 MP4；找不到时会退回最佳单文件格式，仍能下载，但画质可能较低。也可以把 `ffmpeg.exe` 放到 `BiliDrop.exe` 同级目录（或同级的 `bin\` 里）。

### 界面小贴士

- **退出程序**：页面底部的「退出程序」会结束后台服务；如果直接关掉浏览器窗口，服务会保留以便下次快速打开，并在闲置 2 小时后自动退出。
- **重复启动**：再次双击 exe 会复用已运行的本地服务并打开新窗口，不会重复开进程。
- **取消与重试**：下载进行中可点右侧卡片里的「取消下载」；取消或失败后按「重试」会用当前表单里的链接和选项重新开始。若源站连接卡住，取消后重试通常会换到更顺畅的连接。
- **键盘**：在链接输入框中按 Enter 开始下载；Tab 顺序与焦点环已配置，所有按钮都有可读名称。
- **隐私**：界面与接口全部由 `127.0.0.1` 上的本地服务提供，不上传链接、文件或 Cookie，不引用外部字体、CDN、统计脚本或前端框架。

## 单文件 exe 与图标

### BiliDrop.exe

- 版本与大小：应用版本 `1.2.0`，`36,351,933` 字节（约 34.7 MB），单文件、窗口模式（无控制台）。
- SHA-256：`e079b4c78b5c0aa04aabbaef5df1fc4b85c8edb66b93b8f294a38a890dd53e56`
- 打包内容：Python 3.14 运行时、`web_app.py`、网页资源（`web/`）、`bin/yt-dlp.exe`（2026.12.12，已校验）、Tcl/Tk（用于系统文件夹/Cookie 选择对话框）、以及内嵌应用图标。
- 不包含：FFmpeg、命令行旧桌面版入口、任何需要联网加载的前端资源。
- 打包后：只读资源位于 PyInstaller 的解压临时目录，默认下载目录与程序图标位于 exe 同级目录；不会把下载文件写进临时目录。
- 构建工具：PyInstaller `6.22.3`（构建时安装，运行时不需要）。exe 未做代码签名，Windows SmartScreen 可能提示「未知发布者」；确认来源可信后再运行，或直接使用源码方式启动。

### 原创图标

为 BiliDrop 设计了新图标：淡紫圆角底板、奶油色复古小电视、粉色下载托盘、粉色和薄荷色天线球，以及一只白色闪星。它沿用网页主视觉「小收同学」的造型，但为了小尺寸可读性做了加粗简化。

![BiliDrop 图标多尺寸预览](assets/icon-preview.png)

| 文件 | 说明 |
|---|---|
| [assets/bilidrop.ico](assets/bilidrop.ico) | 7 个尺寸的 Windows 图标：16、24、32、48、64、128、256；已嵌入 `BiliDrop.exe` |
| [assets/bilidrop-icon.svg](assets/bilidrop-icon.svg) | 1024×1024 矢量源文件；同时复制为 [web/favicon.svg](web/favicon.svg) 作为网页图标 |
| [assets/bilidrop-icon.png](assets/bilidrop-icon.png) | 512×512 透明 PNG |
| [assets/icon-master.png](assets/icon-master.png) | 1024×1024 透明母版（由 SVG 经 Edge 无头渲染） |
| [assets/icon-preview.png](assets/icon-preview.png) | 浅色/深色背景下的多尺寸预览图 |
| [assets/build_icon.py](assets/build_icon.py) | 从母版重建 `.ico`、512px PNG 与预览图（需要 Pillow，仅开发时使用） |

## 界面与美术

网页界面参考了 [VoltAgent/awesome-design-md](https://github.com/VoltAgent/awesome-design-md) 的 `figma` 设计分析：以纯白画布、黑色胶囊按钮、极细边框和超大标题构成编辑框架，用淡紫、奶油、蜜桃、薄荷与柠檬绿的大色块做节奏，不依赖渐变和大阴影。主视觉「小收同学」是一台屏幕里显示下载箭头、会眨眼、周围飘着录像带和 MP4 贴纸的复古小电视。

- 详细 tokens 与规则见 [docs/DESIGN.md](docs/DESIGN.md)。
- 页面图标全部是同一套线性 SVG；Logo、favicon 与新应用图标均为原创 SVG，不复制任何品牌素材。
- 交互动效：入场错落显现、电视轻轻漂浮、星星闪烁、进度条条纹流动；在 `prefers-reduced-motion: reduce` 下全部静止。
- 响应式：桌面双栏、平板单栏、375px 手机全宽；测试确认无横向溢出。
- 未引入 Figma 专有字体，展示字体回退到 `Segoe UI Variable Display / Microsoft YaHei UI`，等宽标签回退到 `Bahnschrift / Cascadia Mono / Consolas`。

### 界面截图

| 状态 | 截图 |
|---|---|
| 识别到链接后的桌面首屏 | [网页版主界面](screenshots/网页版主界面.png) |
| 下载中（可取消） | [网页版下载中](screenshots/网页版下载中.png) |
| 下载完成 | [网页版已完成](screenshots/网页版已完成.png) |
| 手机宽度 375px | [网页版手机端](screenshots/网页版手机端.png) |
| 旧 Tkinter 桌面版（源码备用） | [桌面版主界面](screenshots/桌面版主界面.png) |

## 源码运行、命令行与备用桌面版

不通过 exe 也可以从源码运行；下载内核与命令行用法保留：

```powershell
# 网页版（源码方式）
python web_app.py

# 只启动本地服务，不打开浏览器（调试用）
python web_app.py --no-browser --port 8765

# 命令行下载
python bili_downloader.py "https://www.bilibili.com/video/BVxxxx" -o "D:\Videos"

# 合集 / 多P 全部下载
python bili_downloader.py "https://www.bilibili.com/video/BVxxxx" --all-parts -o "D:\Videos"

# 需要登录权限时使用自己的 cookies.txt
python bili_downloader.py "https://www.bilibili.com/video/BVxxxx" --cookies "D:\path\cookies.txt"
```

- 双击 [启动桌面版.bat](启动桌面版.bat) 可打开旧 Tkinter 窗口。
- 命令行与网页版共用同一套 `normalize_bilibili_url`、`build_command`、`parse_progress_line`。
- 已加 `--socket-timeout 20`：源站连接长时间无响应时 yt-dlp 会更快进入错误状态，界面同时提供手动取消。

## 文件结构

| 路径 | 用途 |
|---|---|
| [BiliDrop.exe](BiliDrop.exe) | **默认入口**：单文件可执行程序，内置 Python、网页界面、yt-dlp 与图标 |
| [启动下载器.bat](启动下载器.bat) | 双击启动器：优先启动 `BiliDrop.exe`，不存在时回退到 `pythonw web_app.py` |
| [启动桌面版.bat](启动桌面版.bat) | 备用入口：旧 Tkinter 窗口（源码方式） |
| [web_app.py](web_app.py) | 本地网页服务与 API：静态资源、视频解析、封面代理、下载任务、取消、系统对话框、退出 |
| [web/index.html](web/index.html) | 网页结构：SVG 图标库、表单、识别卡、下载动态与原创主视觉 |
| [web/styles.css](web/styles.css) | 设计 tokens 与响应式视觉样式 |
| [web/app.js](web/app.js) | 表单校验、自动识别、下载轮询、取消/重试、日志、退出逻辑 |
| [bili_downloader.py](bili_downloader.py) | 下载内核：CLI、旧桌面版、共享命令构造与进度解析；含冻结运行路径适配 |
| [bin/yt-dlp.exe](bin/yt-dlp.exe) | 下载内核，官方 release 2026.12.12 |
| [assets/](assets/) | 原创图标源文件、多尺寸 ICO、预览图与图标生成脚本 |
| [tests/](tests/) | 20 项离线单元测试（下载器 15 项 + 网页服务辅助逻辑 5 项） |
| [docs/DESIGN.md](docs/DESIGN.md) | 本项目的视觉设计 tokens 与来源说明 |
| [downloads/](downloads/) | 默认保存目录（exe 同级） |

### 网页版 API 一览

| 方法与路径 | 用途 |
|---|---|
| `GET /api/ping`、`GET /api/config` | 健康检查、默认保存目录、ffmpeg 状态 |
| `POST /api/inspect` | 用 yt-dlp 读取标题、UP 主、时长、封面与合集数（带 10 分钟缓存） |
| `GET /api/thumb?url=…` | 仅允许 B 站图片域名的封面代理（内存缓存，限 4 MB） |
| `POST /api/download` | 启动下载任务，返回 `job_id` |
| `GET /api/job/<job_id>` | 读取任务状态、百分比、速度、ETA、日志、输出目录 |
| `POST /api/cancel` | 取消当前任务并结束 yt-dlp 进程树 |
| `POST /api/pick-folder`、`POST /api/pick-cookies` | 打开系统原生选择框（冻结版通过 `--pick-dialog` 自调用子进程） |
| `POST /api/open-folder`、`POST /api/shutdown` | 打开保存目录、退出本地服务 |

## 已验证（2026-12-31）

- **单元测试**：20 项离线测试全部通过（链接规范化、命令构造、进度解析、网页信息摘要、封面域名白名单、错误摘要）。
- **冻结版 exe 端到端**：运行 `BiliDrop.exe --no-browser`，约 `2.05` 秒启动；`/api/ping` 返回版本 `1.2.0`；`/api/config` 返回默认目录为 exe 同级 `downloads`；内置 yt-dlp 成功解析 `BV1uk2kzqEUn`，封面代理返回 JPEG `75,711` 字节；真实下载在 `10.47` 秒内完成，得到 `5,728,972` 字节的 MP4（960×1920、H.264 + AAC、21.824 秒），输出目录无残留临时文件。
- **exe 正常启动**：双击等价启动（无参数）实测能启动本地服务（HTTP 200）并拉起 `--app=http://127.0.0.1:8765/` 的 Edge 应用窗口；测试实例与端口已清理。
- **图标**：从 `BiliDrop.exe` 成功提取嵌入的 32px 小电视图标；`bilidrop.ico` 包含 16/24/32/48/64/128/256 七个尺寸，深浅背景预览均可辨识；新图标已设为网页 favicon。
- **系统对话框辅助进程**：冻结版 `--pick-dialog` 子进程实测能启动并保持运行；**未自动化点击**实际的文件夹/Cookie 选择窗口（需系统 UI 交互）。
- **浏览器端到端（源码版）**：Playwright + Edge 159 的 36/36 项检查通过，覆盖分享文案识别、封面、高级设置、合集开关、取消、重试、完成、375px 无横向溢出和减少动效。
- **早前 90 秒视频**：`BV1i12rz1ESi` 经 CLI／桌面 GUI／网页 E2E 验证为 1080×1920、H.264 + AAC、38,886,733 字节。
- 测试视频、临时下载、构建缓存与测试服务已清理，交付时 `downloads/` 为空。

### 运行离线测试

```powershell
python -X utf8 -m unittest discover -s tests -v
```

## 常见问题

- **SmartScreen 提示未知发布者**：exe 为本地自构建、未签名，属预期现象；确认来源可信后选择「更多信息 → 仍要运行」。源码运行不经过 exe。
- **B 站改版导致解析失败**：从 yt-dlp 官方 release 下载更新版 `yt-dlp.exe` 覆盖 [bin/yt-dlp.exe](bin/yt-dlp.exe)，再用同页 `SHA2-256SUMS` 校验。源码方式重启即可生效；exe 需要重新打包才会带上新内核。
- **下载很慢或卡在某个百分比**：先点「取消下载」，稍等几秒再点「重试」；仍不行时换一个链接或在网络更稳定的环境重试。
- **需要更高画质 / 登录可见内容**：展开「高级设置（Cookie）」，选择自己账号导出的 Netscape 格式 `cookies.txt`。B 站游客清晰度有限，会员内容需要你自己的会员账号，程序不会绕过权限。
- **缺少 ffmpeg**：程序自动使用 `best[ext=mp4]/best` 单文件格式，画质可能较低；安装后（例如 `winget install Gyan.FFmpeg`）或把 `ffmpeg.exe` 放到 exe 同级目录/同级 `bin\`，重新启动程序即可合成最佳画质视频 + 音频。
- **浏览器窗口没有自动打开**：确认本地服务端口没有被占用，或重新双击 exe；也可在浏览器访问 `http://127.0.0.1:8765/`。程序只监听本机回环地址，不对外网开放。
- **不支持的内容**：直播、付费课程、番剧/DRM 等未验证；本工具面向普通公开视频与你有权使用自己账号访问的内容。

## 第三方组件

| 组件 | 版本 / 来源 | 许可与校验 |
|---|---|---|
| yt-dlp | 2026.12.12，[官方 release](https://github.com/yt-dlp/yt-dlp/releases/tag/2026.12.12) | Unlicense；SHA-256 `4ecf269cf8d492df9a1e5c8b52658a2b531bb18cb7739045229707fa3d8c76b6`，与 `bin/SHA2-256SUMS.txt` 一致 |
| FFmpeg | 系统已安装 9.0.2-full_build（WinGet，Gyan 构建） | 未随项目或 exe 打包，仅调用系统可执行文件 |
| PyInstaller | 6.22.3（构建工具，仅打包时使用） | 构建时依赖；不进入运行时 API |
| 设计参考 | VoltAgent/awesome-design-md · `figma/DESIGN.md` | 仅作为设计语言参考；不包含其品牌素材或专有字体 |

运行时不需要 `pip install` 或 `npm install`；图标生成脚本需要本机 Pillow（仅开发时使用）。
