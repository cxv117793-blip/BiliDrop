# BiliDrop 测试报告

- 测试日期：2026-12-31（发布后补充验证，2027-01-01 整理公开版）
- 被测版本：**BiliDrop v1.2.0**（Git tag `v1.2.0`，提交 `1cad0687395229df07fcb7f6a8a67e370f589251`）
- `BiliDrop.exe`：36,351,933 字节，SHA-256 `e079b4c78b5c0aa04aabbaef5df1fc4b85c8edb66b93b8f294a38a890dd53e56`
- 内置 yt-dlp：2026.12.12，SHA-256 `4ecf269cf8d492df9a1e5c8b52658a2b531bb18cb7739045229707fa3d8c76b6`
- 测试环境：Windows 11（10.0.26300）、Python 3.14.0、Microsoft Edge 159.0.4402.78、FFmpeg 9.0.2-full_build（WinGet）
- **结论：99/99 项检查通过，未发现程序功能缺陷。** 本轮测试未改动程序代码或 Release 发布物。

## 总览

| 类别 | 通过/总数 | 结果 | 关键证据 |
|---|---:|---|---|
| 离线单元测试 | 20/20 | 通过 | 在本地 Python 3.13 与 3.14 均返回 `Ran 20 tests ... OK` |
| 命令行实测 | 4/4 | 通过 | 帮助、非法域名、B 站首页、`b23.tv` 短链真实下载与 `ffprobe` |
| 隔离 exe — API 层 | 36/36 | 通过 | 只复制 exe 到空白目录启动；解析、封面、取消/重试、下载、路径防护、二次启动 |
| 网页界面 — Playwright + Edge | 30/30 | 通过 | 真实交互、取消后重试、375px 响应式、减少动效；0 条 console/page error |
| exe 正常启动与辅助进程 | 9/9 | 通过 | 无参数启动拉起本地服务 + Edge 应用窗口；`--pick-dialog` 辅助进程可启动 |
| **合计** | **99/99** | **全部通过** | 下文为明细；测试日志与截图保留在维护者本地 |

## 1. 离线单元测试（20/20）

```powershell
python -X utf8 -m unittest discover -s tests -v
```

- `tests/test_downloader.py`（15 项）：BV/av 展开、分享文案提取、短链/移动端链接、中文标点清理、非法域名与首页拒绝、命令构造（单文件回退、ffmpeg + cookies、合集开关、缺失 Cookie）、进度行解析（已知/估算/未知总量、非法行）、ETA 格式化。
- `tests/test_web_app.py`（5 项）：单视频信息摘要、播放列表取首项与合集数、无封面处理、封面域名白名单、错误摘要优先级。

## 2. 命令行实测（4/4）

| 用例 | 结果 |
|---|---|
| `bili_downloader.py --help` | 退出码 0，列出 URL、`-o/--output`、`--all-parts`、`--cookies` |
| 非 B 站链接 `https://example.com/video/123` | 退出码 2，提示仅支持 B 站（bilibili.com / b23.tv / bili2233.cn） |
| B 站首页 `https://www.bilibili.com/` | 退出码 2，提示“这是 B 站首页，不是具体的视频链接。” |
| `https://b23.tv/BV1Hb2xzGELd` 真实下载 | 退出码 0，成功通过短链解析并合并 MP4 |

- 产物：`BV1Hb2xzGELd`，**3,704,351 字节**，`ffprobe` 显示 12.466625 秒、MP4、**H.264 1920×1080 + AAC**；日志含 `[Merger] Merging formats`，无残留中间文件。

## 3. 隔离 exe 的 API 层（36/36）

将 `BiliDrop.exe` 单独复制到只含该 exe 的空白目录，以 `BiliDrop.exe --no-browser` 启动，确认不依赖仓库源码或本地 Python 文件。

- **启动与配置**：`/api/ping` 返回 `{"ok": true, "app": "bilidrop", "version": "1.2.0"}`；`/api/config` 的默认保存目录为该空白目录的 `downloads`，`ffmpeg_ready=true`，首页 `/` 返回 HTTP 200。
- **解析**：直接链接 `BV1Lp26zkEdK` 解析成功（时长 `0:11`、`is_multi=false`、`parts_count=1`）；`https://b23.tv/BV1Lp26zkEdK` 短链解析成功，视频 ID 与标题和直接链接一致。
- **封面**：代理返回 HTTP 200、`image/jpeg`、**123,218 字节**。
- **错误处理**：非 B 站链接、B 站首页均由 `/api/inspect` 以 HTTP 400 拒绝并返回中文原因；封面对 `file://`、非 B 站域名全部拒绝；非 JSON Content-Type 调用下载返回 HTTP 415；缺少 Cookie 文件返回 HTTP 400 且不破坏已完成任务；未知 API 返回 404 JSON。
- **路径防护**：`/../web_app.py`、`/..%2fweb_app.py`、`/%2e%2e/web_app.py`、`/../bin/yt-dlp.exe` 四种探测全部返回 HTTP 404，没有泄露源码或二进制。
- **取消与重试**：
  - 启动下载后立刻发起第二个下载：HTTP 400“当前已有下载任务进行中…”。
  - 启动后约 0.25 秒调用 `/api/cancel`：任务进入 `cancelled`，状态“已取消下载”，无 error 字段；再次取消返回 HTTP 400“当前没有可取消的下载任务。”
  - 重试：任务完成 `done`、进度 100.0%，轮询期间收到 12 个进度采样点；日志 14 行，含 `[Merger]` 与“文件已保存到”。
  - 最终输出目录只有 1 个 MP4、无 `.part` 残留：**3,194,575 字节**；`ffprobe` 显示 11.100 秒、**H.264 1440×1080 + AAC**。
- **单实例**：再次启动第二份 `--no-browser` 进程，2.17 秒内识别已有实例并退出（退出码 0），原服务仍健康。

## 4. 网页界面 — Playwright + Edge（30/30）

对隔离 exe 的本地服务使用 Edge 159 无头浏览器测试，视口 1440×900：

- **基础与无障碍**：初始就绪状态、页面标题正确；全部按钮有可读名称，全部输入框有关联标签，`header/main/footer` 地标存在。
- **表单校验**：非 B 站链接失焦即显示内联错误；点击“开始下载”不会创建任务；填入合法分享文案后错误自动清除。
- **识别与预览**：分享文案 `【分享】 https://www.bilibili.com/video/BV1uk2kzqEUn/ 复制打开` 自动识别；标题含“年度视频汇报”，标签含 `0:21` 与 `MP4`；**封面真实加载完成（naturalWidth > 0，未落到占位图）**。
- **设置**：高级设置可展开/收起且 `aria-expanded` 同步；Cookie 路径可填入并清除；合集开关可开/关。
- **下载全流程**：点击下载 → 按钮禁用并显示“正在下载…” → 点击取消 → 状态“已取消”、侧栏“下载已取消。”、日志含取消记录、控件恢复 → 点击重试 → 运行中捕获到 41%、10.61 MB/s、已接收 2.0 MB → 完成状态“已完成”、100%、“已保存到本地”、日志含 `[Merger]` 与“文件已保存到” → 输出目录恰好 1 个 MP4：**5,728,972 字节**、21.824 秒、**H.264 960×1920 + AAC**，无 `.part` 临时文件。
- **手机视口**：375×812 下 `scrollWidth == innerWidth == 375`，无横向溢出；预览结果正常显示。
- **减少动效**：`prefers-reduced-motion: reduce` 下 ticker、入场、电视漂浮、眨眼动画的 `animation-name` 均为 `none`。
- **控制台**：0 条 console error、0 条 page error。

## 5. exe 正常启动与辅助进程（9/9）

在隔离目录无参数启动 `BiliDrop.exe`（等同双击）：

- 本地服务成功启动并返回版本 1.2.0；首页 HTTP 200（21,672 字节）。
- 成功观察到命令行带 `--app=http://127.0.0.1:8765/` 的 Edge 应用窗口进程。
- 关闭并清理后：无 `BiliDrop.exe` 进程、Edge 测试窗口已关闭、8765 端口释放。
- `BiliDrop.exe --pick-dialog folder <初始目录> <结果文件>` 辅助进程启动后保持存活，说明冻结后的 Tk 对话框进程能够启动；测试随后清理了该进程。

## 6. 发布后补充验证：Cookie 与高画质（2026-12-31）

- 从本机 Chrome 的 `Default` 配置仅导出 `bilibili.com` 域 Cookie 到本地 `cookies.txt`（最终 28 条，仅 `.bilibili.com` 与 `www.bilibili.com`）；`SESSDATA`、`bili_jct`、`DedeUserID` 等关键 Cookie 存在，登录状态与大会员状态验证通过。
- 账号信息与 Cookie 值仅用于本地验证，未写入本文档、Git 历史或 Release。
- 带 Cookie 后，yt-dlp 对 `BV1i12rz1ESi` 的格式列表中出现 `1080x1920 60fps`（例如格式 `30116`），不再提示缺少该档位。
- 通过 `BiliDrop.exe` 带该 `cookies.txt` 实际下载 `BV1uk2kzqEUn`：得到 **2048×4096、H.264 + AAC、21.824 秒、48,937,458 字节** 的 MP4，明显高于不带 Cookie 时的 960×1920 版本，确认 Cookie 在程序中实际生效。
- `cookies.txt` 已被 `.gitignore` 忽略且从未纳入 Git 跟踪、提交或 Release；请勿分享自己的 Cookie 文件。
- 当前 v1.2.0 需要每次在“高级设置（Cookie）”中选择 `cookies.txt`，不会自动读取。

## 发现的问题

- 未发现程序功能缺陷或阻断性问题。四个层面（单元、CLI、隔离 exe API、浏览器 UI + 启动）全部通过。
- 测试期间只出现过测试工具层面的问题（PowerShell 后台启动继承管道导致等待、测试脚本路径拼接错误），已改用 Python detached Popen 与修正测试脚本；不涉及程序代码。

## 未覆盖与限制

以下场景未做自动化实测，不能视为已通过：

- 系统原生“选择文件夹 / Cookie 文件”弹窗的实际点击与返回值（仅验证辅助进程可启动）。
- 真实登录账号 / 会员 Cookie 下的 1080P60、4K、HDR、大会员或仅登录可见视频下载——已做一次补充实测（见第 6 节），但未覆盖所有档位与账号。
- 合集 / 多 P 的 `--all-parts` 真实批量下载（仅验证界面开关与命令构造）。
- 长时间、大体积视频，跨进程/跨重启续传，源站长时间卡住时的重试表现。
- 未安装 FFmpeg 时回退到单文件格式的真实下载（测试机检测到 FFmpeg）。
- Firefox / Safari 等非 Edge 浏览器与移动端真机。
- 直播、付费课程、番剧/DRM 等特殊内容。
- 无 Python/无网络的全新 Windows 机器上的 SmartScreen / 杀毒软件行为，以及安装器、卸载器（当前为便携 exe）。
- 端口 8765 被**其他程序**占用时自动改用后续端口的行为（仅测试了本程序已有实例时的复用）。
- 2 小时闲置自动退出、多用户/多窗口压力、极端文件名与超长标题。

## 复现基础单元测试

```powershell
python -X utf8 -m unittest discover -s tests -v
```

CI 配置见 [`.github/workflows/tests.yml`](../.github/workflows/tests.yml)，在 Windows runner 上使用 Python 3.13 与 3.14 运行同一组离线测试。

## 建议

1. 继续明确提示：FFmpeg 未内置、exe 未签名、仅限个人学习与已获授权内容。
2. 后续重点人工验证：原生选择弹窗、合集批量下载、无 FFmpeg 回退、跨重启续传。
3. 保持 yt-dlp 内核更新（当前内置 2026.12.12）；B 站改版时优先更新 `bin/yt-dlp.exe` 并重新打包 exe、发布新版本。
