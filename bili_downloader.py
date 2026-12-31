#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""B站视频下载器：输入 B 站链接，把视频保存到本地。

图形界面：直接运行本文件。
命令行：python bili_downloader.py "https://www.bilibili.com/video/BV..." -o "D:\\Videos"

下载由官方开源项目 yt-dlp 完成；仅用于个人学习与已获授权的内容。
"""

from __future__ import annotations

import argparse
import os
import queue
import re
import shutil
import subprocess
import sys
import threading
from pathlib import Path
from urllib.parse import urlparse

try:
    import tkinter as tk
    from tkinter import filedialog, messagebox, ttk
except ImportError:  # 命令行模式不需要 Tk
    tk = None
    filedialog = messagebox = ttk = None

APP_NAME = "B站视频下载器"
FROZEN = bool(getattr(sys, "frozen", False))
# 打包后资源解压到临时 _MEIPASS；可写输出与程序图标放在 exe 同级目录。
RESOURCE_DIR = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parent))
APP_DIR = Path(sys.executable).resolve().parent if FROZEN else RESOURCE_DIR
BASE_DIR = RESOURCE_DIR
YTDLP = RESOURCE_DIR / "bin" / "yt-dlp.exe"


def _default_output_dir() -> Path:
    if not FROZEN:
        return APP_DIR / "downloads"
    portable = APP_DIR / "downloads"
    try:
        portable.mkdir(parents=True, exist_ok=True)
        probe = portable / f".bilidrop-write-test-{os.getpid()}"
        probe.write_text("ok", encoding="utf-8")
        probe.unlink()
        return portable
    except OSError:
        # 便携 exe 被放在不可写目录（如 Program Files）时，保存到用户下载目录。
        fallback = Path.home() / "Downloads" / "BiliDrop"
        try:
            fallback.mkdir(parents=True, exist_ok=True)
        except OSError:
            pass
        return fallback


DEFAULT_OUTPUT = _default_output_dir()

PROGRESS_PREFIX = "PROGRESS|"
PROGRESS_TEMPLATE = (
    "download:PROGRESS|%(progress.downloaded_bytes)s|"
    "%(progress.total_bytes)s|%(progress.total_bytes_estimate)s|"
    "%(progress.speed)s|%(progress.eta)s"
)
# 优先 B 站常见的 H.264 + AAC，兼容性最好；没有时退回任意最佳视频 + 音频。
VIDEO_FORMAT = "bv*[vcodec^=avc]+ba[ext=m4a]/bv*+ba/b"
CREATE_NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0)

BG = "#f5f6fb"
CARD = "#ffffff"
BORDER = "#e3e6f0"
TEXT = "#1d2130"
MUTED = "#6d7388"
ACCENT = "#fb7299"
ACCENT_DARK = "#e45883"
DONE_COLOR = "#1a7f37"
ERROR_COLOR = "#c62828"
FONT = "Microsoft YaHei UI"


def normalize_bilibili_url(raw: object) -> str:
    """把链接、分享文案里的链接、BV 号或 av 号规范成可传给 yt-dlp 的 URL。"""
    if raw is None:
        raise ValueError("请先粘贴 B 站视频链接。")
    text = str(raw).strip()
    if not text:
        raise ValueError("请先粘贴 B 站视频链接。")

    match = re.search(r"https?://[^\s<>\"']+", text)
    candidate = match.group(0) if match else text
    candidate = candidate.strip().rstrip(".,;!?，。；！？、}】》」』")
    while candidate.endswith(")") and candidate.count(")") > candidate.count("("):
        candidate = candidate[:-1]

    if re.fullmatch(r"[Bb][Vv][0-9A-Za-z]{10}", candidate):
        return f"https://www.bilibili.com/video/BV{candidate[2:]}/"
    if re.fullmatch(r"[Aa][Vv]\d+", candidate):
        return f"https://www.bilibili.com/video/av{candidate[2:]}/"

    try:
        parsed = urlparse(candidate)
        host = (parsed.hostname or "").lower()
    except ValueError as exc:
        raise ValueError("链接格式不正确，请粘贴 B 站视频链接。") from exc

    if parsed.scheme.lower() not in ("http", "https"):
        raise ValueError("仅支持 B 站视频链接、b23.tv 分享链接、BV 号或 av 号。")

    allowed_host = (
        host == "bilibili.com"
        or host.endswith(".bilibili.com")
        or host in ("b23.tv", "bili2233.cn")
        or host.endswith(".bili2233.cn")
    )
    if not allowed_host:
        raise ValueError("仅支持 B 站（bilibili.com / b23.tv / bili2233.cn）的链接。")
    if host in ("bilibili.com", "www.bilibili.com", "m.bilibili.com") and parsed.path in ("", "/"):
        raise ValueError("这是 B 站首页，不是具体的视频链接。")
    return candidate


def find_ffmpeg_dir() -> Path | None:
    """找到包含 ffmpeg 的目录；找不到时程序会退回单文件格式。"""
    candidates = [
        APP_DIR / "bin" / "ffmpeg.exe",
        APP_DIR / "ffmpeg.exe",
        RESOURCE_DIR / "bin" / "ffmpeg.exe",
    ]
    which = shutil.which("ffmpeg")
    if which:
        candidates.append(Path(which))
    local = os.environ.get("LOCALAPPDATA")
    if local:
        candidates.append(Path(local) / "Microsoft" / "WinGet" / "Links" / "ffmpeg.exe")
    for candidate in candidates:
        if candidate.is_file():
            return candidate.resolve().parent
    return None


def build_command(
    url: str,
    output_dir: object,
    *,
    all_parts: bool = False,
    cookies: object | None = None,
    ffmpeg_dir: object | None = None,
) -> list[str]:
    """构造 yt-dlp 参数列表；不经过 shell，链接作为最后一个参数传入。"""
    if not YTDLP.is_file():
        raise FileNotFoundError(f"找不到下载内核：{YTDLP}\n请确认 bin\\yt-dlp.exe 存在。")

    cmd = [
        str(YTDLP),
        "--newline",
        "--no-colors",
        "--no-warnings",
        "--encoding",
        "utf-8",
        "--windows-filenames",
        "--socket-timeout",
        "20",
        "--progress-template",
        PROGRESS_TEMPLATE,
        "-P",
        str(Path(output_dir).expanduser().resolve()),
        "-o",
        "%(title)s [%(id)s].%(ext)s",
    ]
    if ffmpeg_dir:
        cmd += [
            "--ffmpeg-location",
            str(ffmpeg_dir),
            "-f",
            VIDEO_FORMAT,
            "--merge-output-format",
            "mp4",
        ]
    else:
        cmd += ["-f", "best[ext=mp4]/best"]
    cmd.append("--yes-playlist" if all_parts else "--no-playlist")
    if cookies:
        cookie_path = Path(cookies).expanduser()
        if not cookie_path.is_file():
            raise FileNotFoundError(f"找不到 Cookie 文件：{cookie_path}")
        cmd += ["--cookies", str(cookie_path.resolve())]
    cmd += ["--", url]
    return cmd


def _to_float(text: str) -> float | None:
    try:
        value = float(text)
    except (TypeError, ValueError):
        return None
    if value != value or value < 0:
        return None
    return value


def parse_progress_line(line: str) -> dict | None:
    """解析 yt-dlp 的自定义进度行；不合法时返回 None。"""
    if not line.startswith(PROGRESS_PREFIX):
        return None
    match = re.match(
        r"^PROGRESS\|([^|]*)\|([^|]*)\|([^|]*)\|([^|]*)\|([^|]*)$", line.strip()
    )
    if not match:
        return None
    downloaded = _to_float(match.group(1))
    if downloaded is None:
        return None
    total = _to_float(match.group(2))
    if not total:
        total = _to_float(match.group(3))
    if total == 0:
        total = None
    percent = min(100.0, downloaded / total * 100.0) if total else None
    return {
        "downloaded": downloaded,
        "total": total,
        "percent": percent,
        "speed": _to_float(match.group(4)),
        "eta": _to_float(match.group(5)),
    }


def format_eta(seconds: float) -> str:
    total = max(0, int(seconds))
    hours, rest = divmod(total, 3600)
    minutes, secs = divmod(rest, 60)
    if hours:
        return f"{hours}:{minutes:02d}:{secs:02d}"
    return f"{minutes}:{secs:02d}"


def format_progress(info: dict) -> str:
    percent = info.get("percent")
    if percent is not None:
        text = f"下载中 {percent:.1f}%"
    else:
        text = f"下载中，已接收 {info.get('downloaded', 0.0) / 1048576:.1f} MB"
    speed = info.get("speed")
    if speed and speed > 0:
        text += f" · {speed / 1048576:.2f} MB/s"
    eta = info.get("eta")
    if percent is not None and eta is not None and eta > 0:
        text += f" · 剩余 {format_eta(eta)}"
    return text


def _kill_process_tree(proc: subprocess.Popen) -> None:
    if proc.poll() is not None:
        return
    if os.name == "nt":
        try:
            subprocess.run(
                ["taskkill", "/PID", str(proc.pid), "/T", "/F"],
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                timeout=10,
                creationflags=CREATE_NO_WINDOW,
                check=False,
            )
        except (OSError, subprocess.SubprocessError):
            pass
    if proc.poll() is None:
        try:
            proc.kill()
        except OSError:
            pass


class DownloaderApp:
    """Tkinter 图形界面：一个链接、一个保存目录、一个下载按钮。"""

    def __init__(self, root: tk.Tk) -> None:
        self.root = root
        self.queue: queue.Queue = queue.Queue()
        self.proc: subprocess.Popen | None = None
        self.busy = False
        self._alive = True
        self._cancel_requested = False
        self.ffmpeg_dir = find_ffmpeg_dir()

        self.url_var = tk.StringVar()
        self.output_var = tk.StringVar(value=str(DEFAULT_OUTPUT))
        self.cookie_var = tk.StringVar()
        self.all_parts_var = tk.BooleanVar(value=False)
        self.status_var = tk.StringVar(value="就绪")

        self._configure_window()
        self._build_ui()
        self.root.protocol("WM_DELETE_WINDOW", self._on_close)
        self.root.after(80, self._poll_queue)
        self.url_entry.focus_set()

        self._append_log("就绪。粘贴 B 站视频链接后点击“开始下载”。")
        if self.ffmpeg_dir is None:
            self._append_log("未找到 ffmpeg：将下载单文件格式，画质可能低于音视频合并方案。")
        else:
            self._append_log(f"ffmpeg 已就绪。默认保存到：{DEFAULT_OUTPUT}")

    def _configure_window(self) -> None:
        self.root.title(APP_NAME)
        self.root.configure(bg=BG)
        screen_w = self.root.winfo_screenwidth()
        screen_h = self.root.winfo_screenheight()
        width = min(900, max(720, screen_w - 80))
        height = min(740, max(690, screen_h - 110))
        x = max(0, (screen_w - width) // 2)
        y = max(10, (screen_h - height) // 2 - 28)
        self.root.geometry(f"{width}x{height}+{x}+{y}")
        self.root.minsize(720, 690)

        if ttk is not None:
            style = ttk.Style(self.root)
            try:
                style.theme_use("clam")
            except tk.TclError:
                pass
            style.configure(
                "Accent.Horizontal.TProgressbar",
                troughcolor="#e9ebf3",
                background=ACCENT,
                darkcolor=ACCENT,
                lightcolor=ACCENT,
                bordercolor="#e9ebf3",
                thickness=10,
            )

    def _card(self, parent: tk.Frame, row: int) -> tk.Frame:
        card = tk.Frame(parent, bg=CARD, highlightbackground=BORDER, highlightthickness=1, bd=0)
        card.grid(row=row, column=0, sticky="ew", pady=(0, 8))
        inner = tk.Frame(card, bg=CARD)
        inner.pack(fill="x", padx=14, pady=8)
        return inner

    @staticmethod
    def _entry(parent: tk.Misc, variable: tk.StringVar) -> tk.Entry:
        return tk.Entry(
            parent,
            textvariable=variable,
            font=(FONT, 10),
            bg="#fbfbfd",
            fg=TEXT,
            relief="flat",
            highlightthickness=1,
            highlightbackground="#dfe2ec",
            highlightcolor=ACCENT,
            insertbackground=TEXT,
            bd=0,
        )

    @staticmethod
    def _small_button(parent: tk.Misc, text: str, command) -> tk.Button:
        return tk.Button(
            parent,
            text=text,
            command=command,
            font=(FONT, 9),
            bg="#f1f3fa",
            fg=TEXT,
            activebackground="#e4e7f4",
            activeforeground=TEXT,
            relief="flat",
            bd=0,
            padx=10,
            pady=5,
            cursor="hand2",
            highlightthickness=0,
        )

    def _build_ui(self) -> None:
        root = tk.Frame(self.root, bg=BG)
        root.pack(fill="both", expand=True, padx=26, pady=(12, 8))
        root.grid_columnconfigure(0, weight=1)
        root.grid_rowconfigure(8, weight=1)

        tk.Label(
            root, text=APP_NAME, bg=BG, fg=TEXT, font=(FONT, 21, "bold"), anchor="w"
        ).grid(row=0, column=0, sticky="w")
        tk.Label(
            root,
            text="粘贴 B 站视频链接，自动选择最佳画质并保存到本地。",
            bg=BG,
            fg=MUTED,
            font=(FONT, 10),
            anchor="w",
        ).grid(row=1, column=0, sticky="w", pady=(2, 8))

        # 1. 链接
        link_card = self._card(root, 2)
        tk.Label(link_card, text="视频链接", bg=CARD, fg=TEXT, font=(FONT, 10, "bold")).pack(anchor="w")
        link_row = tk.Frame(link_card, bg=CARD)
        link_row.pack(fill="x", pady=(4, 0))
        self.url_entry = self._entry(link_row, self.url_var)
        self.url_entry.pack(side="left", fill="x", expand=True, ipady=5, ipadx=2)
        self.url_entry.bind("<Return>", lambda _event: self._start_download())
        self._small_button(link_row, "粘贴", self._paste).pack(side="left", padx=(8, 0), ipady=1)

        # 2. 保存位置
        out_card = self._card(root, 3)
        tk.Label(out_card, text="保存到", bg=CARD, fg=TEXT, font=(FONT, 10, "bold")).pack(anchor="w")
        out_row = tk.Frame(out_card, bg=CARD)
        out_row.pack(fill="x", pady=(4, 0))
        self._entry(out_row, self.output_var).pack(side="left", fill="x", expand=True, ipady=4, ipadx=2)
        self._small_button(out_row, "选择文件夹", self._browse_folder).pack(side="left", padx=(8, 0), ipady=2)
        tk.Label(
            out_card,
            text="默认保存到程序目录下的 downloads 文件夹，可自行修改。",
            bg=CARD,
            fg=MUTED,
            font=(FONT, 9),
            anchor="w",
        ).pack(anchor="w", pady=(3, 0))

        # 3. 选项
        opt_card = self._card(root, 4)
        tk.Label(opt_card, text="下载选项", bg=CARD, fg=TEXT, font=(FONT, 10, "bold")).pack(anchor="w")
        tk.Checkbutton(
            opt_card,
            text="合集 / 多P 全部下载（默认只下载链接对应的单个视频）",
            variable=self.all_parts_var,
            bg=CARD,
            activebackground=CARD,
            selectcolor="#ffffff",
            fg=TEXT,
            font=(FONT, 9),
            anchor="w",
            highlightthickness=0,
            bd=0,
            cursor="hand2",
        ).pack(anchor="w", pady=(1, 2))
        cookie_row = tk.Frame(opt_card, bg=CARD)
        cookie_row.pack(fill="x", pady=(1, 0))
        tk.Label(cookie_row, text="Cookie", bg=CARD, fg=TEXT, font=(FONT, 9)).pack(side="left", padx=(0, 8))
        self._entry(cookie_row, self.cookie_var).pack(side="left", fill="x", expand=True, ipady=3, ipadx=2)
        self._small_button(cookie_row, "选择 cookies.txt", self._browse_cookie).pack(side="left", padx=(8, 0))
        tk.Label(
            opt_card,
            text="可选：需要登录或更高画质时，选择你自己账号导出的 cookies.txt（Netscape 格式）。",
            bg=CARD,
            fg=MUTED,
            font=(FONT, 9),
            anchor="w",
        ).pack(anchor="w", pady=(3, 0))

        # 4. 操作区
        actions = tk.Frame(root, bg=BG)
        actions.grid(row=5, column=0, sticky="ew", pady=(0, 8))
        actions.grid_columnconfigure(1, weight=1)
        self.download_btn = tk.Button(
            actions,
            text="开始下载",
            command=self._start_download,
            bg=ACCENT,
            fg="#ffffff",
            activebackground=ACCENT_DARK,
            activeforeground="#ffffff",
            disabledforeground="#ffffff",
            relief="flat",
            bd=0,
            padx=22,
            pady=8,
            font=(FONT, 11, "bold"),
            cursor="hand2",
            highlightthickness=0,
        )
        self.download_btn.grid(row=0, column=0, sticky="w")
        self.open_btn = self._small_button(actions, "打开保存文件夹", self._open_folder)
        self.open_btn.grid(row=0, column=2, sticky="e", ipady=3)

        self.progress = ttk.Progressbar(
            root, style="Accent.Horizontal.TProgressbar", mode="determinate", maximum=100.0, value=0.0
        )
        self.progress.grid(row=6, column=0, sticky="ew", pady=(0, 4))

        self.status_label = tk.Label(
            root, textvariable=self.status_var, bg=BG, fg=MUTED, font=(FONT, 10), anchor="w"
        )
        self.status_label.grid(row=7, column=0, sticky="ew", pady=(0, 6))

        # 5. 日志
        log_card = tk.Frame(root, bg=CARD, highlightbackground=BORDER, highlightthickness=1, bd=0)
        log_card.grid(row=8, column=0, sticky="nsew", pady=(0, 8))
        log_inner = tk.Frame(log_card, bg=CARD)
        log_inner.pack(fill="both", expand=True, padx=12, pady=8)
        tk.Label(log_inner, text="下载日志", bg=CARD, fg=TEXT, font=(FONT, 10, "bold")).pack(
            anchor="w", pady=(0, 4)
        )
        text_row = tk.Frame(log_inner, bg=CARD)
        text_row.pack(fill="both", expand=True)
        self.log = tk.Text(
            text_row,
            height=4,
            bg="#171a24",
            fg="#e5e7f0",
            insertbackground="#e5e7f0",
            relief="flat",
            bd=0,
            padx=10,
            pady=8,
            wrap="word",
            font=("Consolas", 9),
            state="disabled",
        )
        scrollbar = tk.Scrollbar(text_row, command=self.log.yview, relief="flat", bd=0, width=12)
        self.log.configure(yscrollcommand=scrollbar.set)
        self.log.pack(side="left", fill="both", expand=True)
        scrollbar.pack(side="right", fill="y")

        tk.Label(
            root,
            text="仅限个人学习与已获授权的内容；请勿下载或传播无授权视频。",
            bg=BG,
            fg=MUTED,
            font=(FONT, 9),
            anchor="w",
            justify="left",
            wraplength=680,
        ).grid(row=9, column=0, sticky="w")

    # ---------- 界面回调 ----------
    def _append_log(self, text: str) -> None:
        self.log.configure(state="normal")
        self.log.insert("end", text + "\n")
        line_count = int(self.log.index("end-1c").split(".")[0])
        if line_count > 600:
            self.log.delete("1.0", f"{line_count - 500}.0")
        self.log.see("end")
        self.log.configure(state="disabled")

    def _clear_log(self) -> None:
        self.log.configure(state="normal")
        self.log.delete("1.0", "end")
        self.log.configure(state="disabled")

    def _set_status(self, text: str, tone: str = "muted") -> None:
        colors = {"muted": MUTED, "accent": ACCENT_DARK, "done": DONE_COLOR, "error": ERROR_COLOR}
        self.status_var.set(text)
        self.status_label.configure(fg=colors.get(tone, MUTED))

    def _set_busy(self, busy: bool) -> None:
        self.busy = busy
        if busy:
            self.download_btn.configure(state="disabled", bg="#f3b4c8", cursor="arrow")
        else:
            self.download_btn.configure(state="normal", bg=ACCENT, cursor="hand2")

    def _paste(self) -> None:
        try:
            text = self.root.clipboard_get()
        except tk.TclError:
            self._set_status("剪贴板里没有可用的文本。", "error")
            return
        text = text.strip().replace("\r", " ").replace("\n", " ")
        if not text:
            self._set_status("剪贴板是空的。", "error")
            return
        self.url_var.set(text)
        self.url_entry.focus_set()
        self.url_entry.icursor("end")
        self._set_status("已粘贴，点击“开始下载”或按回车。", "muted")

    def _browse_folder(self) -> None:
        current = Path(self.output_var.get().strip() or DEFAULT_OUTPUT).expanduser()
        initial = str(current) if current.is_dir() else str(BASE_DIR)
        chosen = filedialog.askdirectory(parent=self.root, title="选择保存文件夹", initialdir=initial)
        if chosen:
            self.output_var.set(chosen)

    def _browse_cookie(self) -> None:
        chosen = filedialog.askopenfilename(
            parent=self.root,
            title="选择 cookies.txt（Netscape 格式）",
            initialdir=str(BASE_DIR),
            filetypes=[("Cookie 文本文件", "*.txt"), ("所有文件", "*.*")],
        )
        if chosen:
            self.cookie_var.set(chosen)
            self._set_status("已选择 Cookie 文件；只在你自己的账号下使用。", "muted")

    def _open_folder(self) -> None:
        folder = Path(self.output_var.get().strip() or DEFAULT_OUTPUT).expanduser()
        try:
            folder = folder.resolve()
            folder.mkdir(parents=True, exist_ok=True)
            if os.name == "nt":
                os.startfile(str(folder))  # type: ignore[attr-defined]
            else:
                subprocess.Popen(["xdg-open", str(folder)])
        except OSError as exc:
            self._set_status(f"无法打开文件夹：{exc}", "error")

    def _start_download(self) -> None:
        if self.busy:
            return
        try:
            url = normalize_bilibili_url(self.url_var.get())
        except ValueError as exc:
            self._set_status(str(exc), "error")
            messagebox.showwarning("链接无效", str(exc), parent=self.root)
            self.url_entry.focus_set()
            return

        out_text = self.output_var.get().strip() or str(DEFAULT_OUTPUT)
        try:
            out_dir = Path(out_text).expanduser().resolve()
            out_dir.mkdir(parents=True, exist_ok=True)
        except OSError as exc:
            messagebox.showerror(
                "保存位置不可用", f"无法创建保存文件夹：\n{out_text}\n\n{exc}", parent=self.root
            )
            return

        cookies = self.cookie_var.get().strip() or None
        if cookies and not Path(cookies).expanduser().is_file():
            self._set_status("Cookie 文件不存在。", "error")
            messagebox.showwarning(
                "Cookie 文件不存在",
                f"找不到 Cookie 文件：\n{cookies}\n\n请重新选择，或清空该项后直接下载公开视频。",
                parent=self.root,
            )
            return

        try:
            cmd = build_command(
                url,
                out_dir,
                all_parts=self.all_parts_var.get(),
                cookies=cookies,
                ffmpeg_dir=self.ffmpeg_dir,
            )
        except (OSError, ValueError) as exc:
            messagebox.showerror("无法开始下载", str(exc), parent=self.root)
            return

        self._cancel_requested = False
        self._clear_log()
        self._append_log(f"链接：{url}")
        self._append_log(f"保存到：{out_dir}")
        self._append_log("正在启动 yt-dlp…")
        self._set_status("正在解析链接，请稍候…", "accent")
        self.progress["value"] = 0.0
        self._set_busy(True)
        threading.Thread(target=self._download_worker, args=(cmd, str(out_dir)), daemon=True).start()

    def _download_worker(self, cmd: list[str], out_dir: str) -> None:
        proc: subprocess.Popen | None = None
        last_lines: list[str] = []
        try:
            proc = subprocess.Popen(
                cmd,
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
                text=True,
                encoding="utf-8",
                errors="replace",
                bufsize=1,
                creationflags=CREATE_NO_WINDOW,
            )
            self.proc = proc
            if self._cancel_requested:
                _kill_process_tree(proc)
                self.queue.put(("done", -3, "已取消", out_dir))
                return
            assert proc.stdout is not None
            for raw in proc.stdout:
                line = raw.rstrip("\r\n")
                if not line:
                    continue
                info = parse_progress_line(line)
                if info is not None:
                    self.queue.put(("progress", info))
                    continue
                if line.startswith(PROGRESS_PREFIX):
                    continue
                fallback = re.match(r"\[download\]\s+(\d+(?:\.\d+)?)%", line)
                if fallback:
                    self.queue.put(
                        (
                            "progress",
                            {
                                "percent": float(fallback.group(1)),
                                "downloaded": 0.0,
                                "total": None,
                                "speed": None,
                                "eta": None,
                            },
                        )
                    )
                    continue
                self.queue.put(("log", line))
                last_lines.append(line)
                del last_lines[:-5]
                if any(
                    tag in line
                    for tag in ("[Merger]", "[VideoRemuxer]", "[FixupM3u8]", "[ExtractAudio]")
                ):
                    self.queue.put(("status", "正在合并音视频…", "accent"))
            code = proc.wait()
            self.queue.put(("done", code, "\n".join(last_lines), out_dir))
        except Exception as exc:  # 后台线程必须把错误交回界面
            self.queue.put(("log", f"[错误] {exc}"))
            self.queue.put(("done", -1, str(exc), out_dir))
        finally:
            self.proc = None

    def _apply_progress(self, info: dict) -> None:
        percent = info.get("percent")
        if percent is not None:
            self.progress["value"] = max(0.0, min(100.0, percent))
        self._set_status(format_progress(info), "accent")

    def _poll_queue(self) -> None:
        try:
            while True:
                event = self.queue.get_nowait()
                kind = event[0]
                if kind == "log":
                    self._append_log(event[1])
                elif kind == "progress":
                    self._apply_progress(event[1])
                elif kind == "status":
                    self._set_status(event[1], event[2])
                elif kind == "done":
                    self._finish(*event[1:])
        except queue.Empty:
            pass
        if self._alive:
            self.root.after(80, self._poll_queue)

    def _finish(self, code: int, detail: str, out_dir: str) -> None:
        self._set_busy(False)
        if code == 0:
            self.progress["value"] = 100.0
            self._set_status("下载完成，文件已保存。", "done")
            self._append_log(f"[完成] 文件已保存到：{out_dir}")
            messagebox.showinfo(
                "下载完成",
                f"视频已保存到：\n{out_dir}\n\n点击“打开保存文件夹”即可查看。",
                parent=self.root,
            )
            return

        self.progress["value"] = 0.0
        self._set_status("下载失败，请查看下载日志。", "error")
        self._append_log("[失败] 未能完成下载，请查看上面的日志。")
        tail = (detail or "").strip().splitlines()
        extra = ("\n\n最后一条信息：\n" + tail[-1][:400]) if tail else ""
        messagebox.showerror(
            "下载失败",
            "未能下载这个视频。请检查链接是否有效、网络是否正常；"
            "需要登录的视频请选择 cookie 文件后重试。" + extra,
            parent=self.root,
        )

    def _on_close(self) -> None:
        if self.busy:
            if not messagebox.askyesno(
                "正在下载", "下载尚未完成，退出会中断下载。确定退出吗？", parent=self.root
            ):
                return
            self._cancel_requested = True
            if self.proc is not None:
                _kill_process_tree(self.proc)
        self._alive = False
        self.root.destroy()


def run_cli(raw_url: str, output_dir: str, all_parts: bool = False, cookies: str | None = None) -> int:
    url = normalize_bilibili_url(raw_url)
    try:
        out_dir = Path(output_dir).expanduser().resolve()
        out_dir.mkdir(parents=True, exist_ok=True)
    except OSError as exc:
        raise OSError(f"无法创建保存文件夹 {output_dir}：{exc}") from exc

    ffmpeg_dir = find_ffmpeg_dir()
    if ffmpeg_dir is None:
        print(
            "提示：未找到 ffmpeg，将下载单文件格式；安装 ffmpeg 后可自动合成更高画质。",
            file=sys.stderr,
            flush=True,
        )
    cmd = build_command(
        url, out_dir, all_parts=all_parts, cookies=cookies, ffmpeg_dir=ffmpeg_dir
    )
    print(f"链接：{url}\n保存到：{out_dir}\n开始下载…\n", flush=True)

    proc = subprocess.Popen(
        cmd,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
        encoding="utf-8",
        errors="replace",
        bufsize=1,
    )
    in_progress = False
    try:
        assert proc.stdout is not None
        for raw in proc.stdout:
            line = raw.rstrip("\r\n")
            if not line:
                continue
            info = parse_progress_line(line)
            if info is not None:
                sys.stdout.write("\r" + format_progress(info) + "   ")
                sys.stdout.flush()
                in_progress = True
                continue
            if line.startswith(PROGRESS_PREFIX):
                continue
            fallback = re.match(r"\[download\]\s+(\d+(?:\.\d+)?)%", line)
            if fallback:
                info = {
                    "downloaded": 0.0,
                    "total": None,
                    "percent": float(fallback.group(1)),
                    "speed": None,
                    "eta": None,
                }
                sys.stdout.write("\r" + format_progress(info) + "   ")
                sys.stdout.flush()
                in_progress = True
                continue
            if in_progress:
                sys.stdout.write("\n")
                in_progress = False
            print(line, flush=True)
        code = proc.wait()
    except KeyboardInterrupt:
        _kill_process_tree(proc)
        print("\n已取消。", file=sys.stderr)
        return 130

    if in_progress:
        print()
    print()
    if code == 0:
        print(f"下载完成，文件保存在：{out_dir}")
        return 0
    print(f"下载失败（yt-dlp 退出码 {code}）。请查看上方日志。", file=sys.stderr)
    return code if code > 0 else 1


def run_gui() -> int:
    if tk is None:
        print("当前 Python 没有安装 Tkinter，无法显示图形界面；可使用命令行模式。", file=sys.stderr)
        return 1
    try:
        root = tk.Tk()
    except tk.TclError as exc:
        print(f"无法创建图形窗口：{exc}", file=sys.stderr)
        return 1
    DownloaderApp(root)
    root.mainloop()
    return 0


def main(argv: list[str] | None = None) -> int:
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            try:
                stream.reconfigure(errors="replace")
            except Exception:
                pass

    parser = argparse.ArgumentParser(
        prog="bili_downloader.py",
        description="输入 B 站视频链接，把视频保存到本地（仅限个人学习与已获授权的内容）。不带参数运行会打开图形界面。",
    )
    parser.add_argument("url", nargs="?", help="B 站视频链接、b23.tv 分享链接、BV 号或 av 号")
    parser.add_argument("-o", "--output", default=str(DEFAULT_OUTPUT), help="保存文件夹（默认 downloads）")
    parser.add_argument("--all-parts", action="store_true", help="合集或多 P 视频全部下载（默认只下载单个）")
    parser.add_argument("--cookies", metavar="FILE", help="可选的 Netscape 格式 cookies.txt（使用你自己的账号）")
    args = parser.parse_args(argv)

    if args.url is None:
        return run_gui()
    try:
        return run_cli(args.url, args.output, args.all_parts, args.cookies)
    except (ValueError, FileNotFoundError, OSError) as exc:
        print(f"错误：{exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
