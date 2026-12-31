# Changelog

本项目的主要变更记录。发布二进制与校验值见 [GitHub Releases](https://github.com/cxv117793-blip/BiliDrop/releases)。

## [Unreleased] — 2027-01-01

### Added

- 添加 [MIT License](LICENSE)（覆盖本项目原创代码、文档与美术；第三方组件遵循各自许可）。
- 添加公开展示的 [测试报告](docs/TESTING.md)：99/99 项检查及 Cookie/高画质补充验证。
- 添加 GitHub Actions 工作流 [`.github/workflows/tests.yml`](.github/workflows/tests.yml)，在 Windows 上使用 Python 3.13 与 3.14 运行 20 项离线单元测试。
- 添加 [`.gitattributes`](.gitattributes) 统一文本换行并标记二进制文件。
- README 增加状态徽章、目录、截图展示、Cookie 安全说明、第三方许可说明与更完整的常见问题。

### Security

- `.gitignore` 新增 `cookies.txt` 与 `*.cookies.txt`，防止本地登录凭据被误提交。

## [1.2.0] — 2026-12-31

首个公开发布版本，Tag `v1.2.0`。

### Added

- **单文件 `BiliDrop.exe`**（约 34.7 MB，Windows 窗口程序，无需安装 Python）：内置 Python 3.14 运行时、本地网页界面、yt-dlp 2026.12.12、Tcl/Tk 对话框支持与原创图标。
- **本地网页工作台**：黑白编辑排版 + 粉彩色块；原创 SVG 角色“小收同学”；支持链接 / 分享文案 / `b23.tv` 短链 / BV 号 / av 号输入。
- **视频解析与预览**：自动展示封面、标题、UP 主、时长；封面通过仅允许 Bilibili 域名的本地代理加载。
- **下载体验**：实时进度、速度、ETA、已接收大小；取消下载、失败后重试、运行日志；自动选择可用的最佳 H.264 + AAC 并合并为 MP4。
- **选项**：合集 / 多 P 全部下载开关；可选 `cookies.txt`（Netscape 格式）；系统原生文件夹 / Cookie 选择对话框。
- **稳定性**：下载任务单实例、任务冲突拒绝、`--socket-timeout 20`、源站长时间卡住时可取消重试；本地服务退出与闲置自动回收。
- **原创图标**：`assets/bilidrop-icon.svg`、`assets/bilidrop.ico`（16/24/32/48/64/128/256 七帧）、`assets/bilidrop-icon.png` 与多尺寸预览；同时作为网页 favicon。
- **设计文档**：[docs/DESIGN.md](docs/DESIGN.md)。
- **兼容保留**：Python 命令行与旧 Tkinter 桌面版（`启动桌面版.bat`）；新增冻结运行路径与默认目录回退逻辑。
- **测试**：20 项离线单元测试；发布前完成 exe 隔离目录 API、浏览器 UI、正常启动与真实视频下载等 99 项检查。

### Known Limitations

- FFmpeg 未内置于 exe；缺少 FFmpeg 时退回单文件格式，画质可能较低。
- exe 未做代码签名，Windows SmartScreen 可能提示未知发布者；可从源码运行或使用受信任的代码签名证书签名。
- Cookie 需要用户在界面中手动选择；当前不会自动读取，且发布物不包含任何 Cookie 或个人登录凭据。
- 直播、付费课程、番剧/DRM、真实批量合集下载等场景未验证；仅用于个人学习与已获授权的内容。
