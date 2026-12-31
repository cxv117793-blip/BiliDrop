#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""BiliDrop 本地网页版：打开浏览器里的下载工作台，下载仍由 yt-dlp 完成。

仅用于个人学习与已获授权的内容。服务只监听 127.0.0.1，不对外网开放。
"""

from __future__ import annotations

import argparse
import ctypes
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import threading
import time
import traceback
import urllib.error
import urllib.parse
import urllib.request
import uuid
import webbrowser
from collections import OrderedDict
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import bili_downloader as core

APP_NAME = "BiliDrop"
APP_ID = "bilidrop"
APP_VERSION = "1.2.0"
BASE_DIR = core.APP_DIR
RESOURCE_DIR = core.RESOURCE_DIR
WEB_DIR = RESOURCE_DIR / "web"
DEFAULT_PORT = 8765
MAX_BODY = 64 * 1024
MAX_LOGS = 260
MAX_THUMB_BYTES = 4 * 1024 * 1024
INSPECT_TTL = 600
IDLE_EXIT_SECONDS = 2 * 3600
CREATE_NO_WINDOW = core.CREATE_NO_WINDOW

INFO_CMD_EXTRA = [
    "--no-warnings",
    "--no-colors",
    "--encoding",
    "utf-8",
    "--skip-download",
    "--dump-single-json",
    "--no-playlist",
]

# --------------------------------------------------------------------------- #
# 下载任务
# --------------------------------------------------------------------------- #
class DownloadJob:
    def __init__(self, job_id: str, url: str, out_dir: str) -> None:
        self.id = job_id
        self.url = url
        self.output_dir = out_dir
        self.state = "running"
        self.percent: float | None = 0.0
        self.speed: float | None = None
        self.eta: float | None = None
        self.downloaded: float | None = None
        self.total: float | None = None
        self.status = "正在解析链接…"
        self.cancelled = False
        self.logs: list[str] = []
        self.error: str | None = None
        self.started_at = time.time()
        self.finished_at: float | None = None
        self.proc: subprocess.Popen | None = None


class AppState:
    def __init__(self) -> None:
        self.lock = threading.RLock()
        self.job: DownloadJob | None = None
        self.inspect_cache: dict[str, tuple[float, dict]] = {}
        self.thumb_cache: "OrderedDict[str, tuple[bytes, str]]" = OrderedDict()
        self.last_request = time.monotonic()
        self.ffmpeg_dir = core.find_ffmpeg_dir()
        self.default_output = str(core.DEFAULT_OUTPUT.resolve())
        Path(self.default_output).mkdir(parents=True, exist_ok=True)

    def touch(self) -> None:
        self.last_request = time.monotonic()

    def has_running_job(self) -> bool:
        with self.lock:
            return bool(self.job and self.job.state == "running")

    def start_job(self, payload: dict) -> str:
        url = core.normalize_bilibili_url(payload.get("url"))
        raw_out = str(payload.get("output_dir") or "").strip() or self.default_output
        out_dir = Path(raw_out).expanduser()
        try:
            out_dir = out_dir.resolve()
            out_dir.mkdir(parents=True, exist_ok=True)
        except OSError as exc:
            raise ValueError(f"无法创建保存文件夹：{exc}") from exc
        all_parts = bool(payload.get("all_parts"))
        cookies = str(payload.get("cookies") or "").strip() or None
        cmd = core.build_command(
            url, out_dir, all_parts=all_parts, cookies=cookies, ffmpeg_dir=self.ffmpeg_dir
        )

        with self.lock:
            if self.job and self.job.state == "running":
                raise ValueError("当前已有下载任务进行中，请等它完成后再开始下一条。")
            job = DownloadJob(uuid.uuid4().hex[:12], url, str(out_dir))
            self.job = job

        threading.Thread(target=self._run_job, args=(job, cmd), daemon=True).start()
        return job.id

    def cancel_job(self, job_id: str) -> None:
        proc: subprocess.Popen | None = None
        with self.lock:
            job = self.job
            if job is None or job.id != job_id or job.state != "running":
                raise ValueError("当前没有可取消的下载任务。")
            job.cancelled = True
            job.status = "正在取消…"
            proc = job.proc
        if proc is not None:
            core._kill_process_tree(proc)

    def _run_job(self, job: DownloadJob, cmd: list[str]) -> None:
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
            job.proc = proc
            if job.cancelled:
                core._kill_process_tree(proc)
                with self.lock:
                    job.state = "cancelled"
                    job.status = "已取消下载"
                    job.error = None
                    job.speed = None
                    job.eta = None
                    job.logs.append("[已取消] 下载已停止。")
                return
            assert proc.stdout is not None
            for raw in proc.stdout:
                line = raw.rstrip("\r\n")
                if not line:
                    continue
                info = core.parse_progress_line(line)
                if info is not None:
                    with self.lock:
                        job.percent = info["percent"]
                        job.speed = info.get("speed")
                        job.eta = info.get("eta")
                        job.downloaded = info.get("downloaded")
                        job.total = info.get("total")
                        job.status = core.format_progress(info)
                    continue
                if line.startswith(core.PROGRESS_PREFIX):
                    continue
                fallback = re.match(r"\[download\]\s+(\d+(?:\.\d+)?)%", line)
                if fallback:
                    with self.lock:
                        job.percent = float(fallback.group(1))
                        job.speed = None
                        job.eta = None
                        job.downloaded = None
                        job.total = None
                        job.status = f"下载中 {job.percent:.1f}%"
                    continue

                last_lines.append(line)
                del last_lines[:-5]
                with self.lock:
                    job.logs.append(line)
                    del job.logs[:-MAX_LOGS]
                    if any(
                        tag in line
                        for tag in ("[Merger]", "[VideoRemuxer]", "[FixupM3u8]", "[ExtractAudio]")
                    ):
                        job.status = "正在合并音视频…"
                        job.percent = 100.0 if job.percent is not None else 100.0
                        job.speed = None
                        job.eta = None
                        job.downloaded = None
                        job.total = None
            code = proc.wait()
            with self.lock:
                job.speed = None
                job.eta = None
                if code == 0:
                    job.state = "done"
                    job.percent = 100.0
                    job.status = "已保存到本地"
                    job.logs.append(f"[完成] 文件已保存到：{job.output_dir}")
                elif job.cancelled:
                    job.state = "cancelled"
                    job.status = "已取消下载"
                    job.error = None
                    job.logs.append("[已取消] 下载已停止。")
                else:
                    job.state = "error"
                    job.status = "下载失败，请查看日志"
                    job.error = last_lines[-1][-320:] if last_lines else f"yt-dlp 退出码 {code}"
                    job.logs.append("[失败] 下载没有完成，请检查日志后重试。")
                del job.logs[:-MAX_LOGS]
        except Exception as exc:
            with self.lock:
                job.state = "error"
                job.status = "下载失败"
                job.error = str(exc)[:320]
                job.logs.append(f"[错误] {exc}")
                job.speed = None
                job.eta = None
        finally:
            with self.lock:
                job.finished_at = time.time()
                job.proc = None

    def job_snapshot(self, job_id: str) -> dict | None:
        with self.lock:
            job = self.job
            if job is None or job.id != job_id:
                return None
            return {
                "ok": True,
                "job_id": job.id,
                "state": job.state,
                "percent": job.percent,
                "speed": job.speed,
                "eta": job.eta,
                "downloaded": job.downloaded,
                "total": job.total,
                "status": job.status,
                "logs": list(job.logs),
                "error": job.error,
                "output_dir": job.output_dir,
                "url": job.url,
                "started_at": job.started_at,
                "finished_at": job.finished_at,
            }


# --------------------------------------------------------------------------- #
# 信息解析、封面代理与系统对话框
# --------------------------------------------------------------------------- #
def _popen_kwargs() -> dict:
    return {
        "stdout": subprocess.PIPE,
        "stderr": subprocess.PIPE,
        "text": True,
        "encoding": "utf-8",
        "errors": "replace",
        "creationflags": CREATE_NO_WINDOW,
    }


def run_capture(cmd: list[str], timeout: float) -> tuple[int, str, str]:
    proc = subprocess.Popen(cmd, **_popen_kwargs())
    try:
        out, err = proc.communicate(timeout=timeout)
        return proc.returncode, out, err
    except subprocess.TimeoutExpired:
        core._kill_process_tree(proc)
        try:
            out, err = proc.communicate(timeout=3)
        except Exception:
            out, err = "", ""
        return -9, out or "", (err or "") + "\n读取超时"


def last_error_line(err: str) -> str:
    lines = [line.strip() for line in (err or "").splitlines() if line.strip()]
    for line in reversed(lines):
        if line.startswith("ERROR:"):
            return line[6:].strip()[:260]
    return lines[-1][:260] if lines else ""


def _format_duration(seconds: object) -> str:
    try:
        total = max(0, int(float(seconds)))  # type: ignore[arg-type]
    except (TypeError, ValueError):
        return ""
    hours, rest = divmod(total, 3600)
    minutes, secs = divmod(rest, 60)
    if hours:
        return f"{hours}:{minutes:02d}:{secs:02d}"
    return f"{minutes}:{secs:02d}"


def summarize_info(raw: dict) -> dict:
    entries = [e for e in (raw.get("entries") or []) if isinstance(e, dict)]
    if entries:
        info = dict(entries[0])
    else:
        info = raw
    title = str(info.get("title") or raw.get("title") or "未命名视频")
    uploader = str(info.get("uploader") or info.get("channel") or raw.get("uploader") or "")
    duration = info.get("duration") or raw.get("duration")
    duration_string = str(info.get("duration_string") or _format_duration(duration))
    thumbnails = info.get("thumbnails") or []
    thumbnail = info.get("thumbnail")
    if not thumbnail and thumbnails:
        thumbnail = thumbnails[-1].get("url") if isinstance(thumbnails[-1], dict) else None
    if isinstance(thumbnail, str) and thumbnail.startswith("//"):
        thumbnail = "https:" + thumbnail
    cover_url = None
    if isinstance(thumbnail, str) and thumbnail.startswith(("http://", "https://")):
        cover_url = "/api/thumb?url=" + urllib.parse.quote(thumbnail, safe="")

    try:
        parts_count = int(raw.get("playlist_count") or len(entries) or 1)
    except (TypeError, ValueError):
        parts_count = 1
    is_multi = bool(raw.get("_type") == "playlist" or len(entries) > 1 or parts_count > 1)
    return {
        "id": str(info.get("id") or raw.get("id") or ""),
        "title": title[:200],
        "uploader": uploader[:80],
        "duration": _format_duration(duration),
        "duration_string": duration_string[:20],
        "cover_url": cover_url,
        "webpage_url": str(info.get("webpage_url") or raw.get("webpage_url") or ""),
        "is_multi": is_multi,
        "parts_count": parts_count,
    }


def inspect_url(state: AppState, raw_url: object) -> dict:
    url = core.normalize_bilibili_url(raw_url)
    now = time.monotonic()
    with state.lock:
        cached = state.inspect_cache.get(url)
        if cached and now - cached[0] < INSPECT_TTL:
            return cached[1]
    cmd = [str(core.YTDLP)] + INFO_CMD_EXTRA + ["--", url]
    if not core.YTDLP.is_file():
        raise RuntimeError("找不到下载内核 bin\\yt-dlp.exe")
    code, out, err = run_capture(cmd, timeout=45)
    if code != 0:
        raise RuntimeError(last_error_line(err) or "无法读取这条链接的视频信息")
    try:
        raw = json.loads(out)
    except json.JSONDecodeError as exc:
        raise RuntimeError("视频信息解析失败") from exc
    data = summarize_info(raw)
    with state.lock:
        state.inspect_cache[url] = (time.monotonic(), data)
    return data


def _allowed_thumb_host(host: str) -> bool:
    host = (host or "").lower()
    return host.endswith(
        (".hdslb.com", ".bilibili.com", ".bilivideo.com", ".biliimg.com")
    ) and not host.endswith(".")


def fetch_thumbnail(state: AppState, url: str) -> tuple[bytes, str]:
    parsed = urllib.parse.urlparse(url)
    if parsed.scheme not in ("http", "https") or not _allowed_thumb_host(parsed.hostname or ""):
        raise ValueError("不支持的封面地址")
    with state.lock:
        cached = state.thumb_cache.get(url)
        if cached:
            state.thumb_cache.move_to_end(url)
            return cached
    request = urllib.request.Request(
        url,
        headers={
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36",
            "Referer": "https://www.bilibili.com/",
        },
    )
    try:
        with urllib.request.urlopen(request, timeout=10) as response:
            ctype = response.headers.get_content_type()
            if ctype not in ("image/jpeg", "image/png", "image/webp", "image/avif", "image/gif"):
                raise ValueError("封面返回的不是图片")
            data = response.read(MAX_THUMB_BYTES + 1)
    except (urllib.error.URLError, OSError) as exc:
        raise RuntimeError(f"封面下载失败：{exc}") from exc
    if len(data) > MAX_THUMB_BYTES:
        raise RuntimeError("封面文件过大")
    with state.lock:
        state.thumb_cache[url] = (data, ctype)
        while len(state.thumb_cache) > 24:
            state.thumb_cache.popitem(last=False)
    return data, ctype


def pick_dialog(kind: str, initial: str) -> str:
    """在独立进程里显示系统原生选择框；结果由父进程从临时文件读取（兼容无控制台的 exe）。"""
    import tkinter as tk
    from tkinter import filedialog

    root = tk.Tk()
    root.withdraw()
    try:
        root.attributes("-topmost", True)
    except tk.TclError:
        pass
    kwargs = {"parent": root}
    if initial and Path(initial).is_dir():
        kwargs["initialdir"] = initial
    if kind == "folder":
        kwargs["title"] = "选择保存文件夹"
        path = filedialog.askdirectory(**kwargs)
    else:
        kwargs["title"] = "选择 cookies.txt"
        kwargs["filetypes"] = [("Cookie 文本文件", "*.txt"), ("所有文件", "*.*")]
        path = filedialog.askopenfilename(**kwargs)
    try:
        root.destroy()
    except Exception:
        pass
    return path or ""


def pick_path(kind: str, initial: str) -> str | None:
    fd, result_file = tempfile.mkstemp(prefix="bilidrop-pick-", suffix=".txt")
    os.close(fd)
    result_path = Path(result_file)
    try:
        cmd = [sys.executable]
        if not getattr(sys, "frozen", False):
            cmd.append(str(Path(__file__).resolve()))
        cmd += ["--pick-dialog", kind, initial or "", str(result_path)]
        result = subprocess.run(
            cmd,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            timeout=600,
            creationflags=CREATE_NO_WINDOW,
        )
        if result.returncode != 0:
            raise RuntimeError(f"系统选择窗口未能正常打开（退出码 {result.returncode}）")
        chosen = result_path.read_text(encoding="utf-8").strip() if result_path.is_file() else ""
        return chosen or None
    except RuntimeError:
        raise
    except (OSError, subprocess.SubprocessError, UnicodeError) as exc:
        raise RuntimeError(f"无法打开系统选择窗口：{exc}") from exc
    finally:
        try:
            result_path.unlink(missing_ok=True)
        except OSError:
            pass


def open_folder(path: object, state: AppState) -> str:
    raw = str(path or "").strip() or state.default_output
    folder = Path(raw).expanduser()
    try:
        folder = folder.resolve()
        folder.mkdir(parents=True, exist_ok=True)
        if os.name == "nt":
            os.startfile(str(folder))  # type: ignore[attr-defined]
        else:
            subprocess.Popen(["xdg-open", str(folder)])
    except OSError as exc:
        raise OSError(f"无法打开文件夹：{exc}") from exc
    return str(folder)


# --------------------------------------------------------------------------- #
# HTTP 服务
# --------------------------------------------------------------------------- #
class BiliServer(ThreadingHTTPServer):
    daemon_threads = True
    allow_reuse_address = True

    def __init__(self, address, handler, state: AppState) -> None:
        self.state = state
        super().__init__(address, handler)


class Handler(SimpleHTTPRequestHandler):
    server_version = "BiliDrop/1.1"

    def __init__(self, *args, **kwargs) -> None:
        super().__init__(*args, directory=str(WEB_DIR), **kwargs)

    def log_message(self, fmt: str, *args) -> None:  # 安静运行
        return

    def end_headers(self) -> None:
        self.send_header("Cache-Control", "no-cache")
        self.send_header("X-Content-Type-Options", "nosniff")
        super().end_headers()

    @property
    def state(self) -> AppState:
        return self.server.state  # type: ignore[attr-defined]

    def _json(self, payload: dict, status: int = 200) -> None:
        body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def _read_json(self) -> dict | None:
        ctype = (self.headers.get("Content-Type") or "").lower()
        if "application/json" not in ctype:
            self._json({"ok": False, "error": "请求必须为 JSON"}, 415)
            return None
        try:
            length = int(self.headers.get("Content-Length") or 0)
        except ValueError:
            length = 0
        if length <= 0:
            return {}
        if length > MAX_BODY:
            self._json({"ok": False, "error": "请求体过大"}, 413)
            return None
        try:
            payload = json.loads(self.rfile.read(length).decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError):
            self._json({"ok": False, "error": "JSON 格式不正确"}, 400)
            return None
        if not isinstance(payload, dict):
            self._json({"ok": False, "error": "JSON 必须是对象"}, 400)
            return None
        return payload

    def do_GET(self) -> None:
        self.state.touch()
        parsed = urllib.parse.urlparse(self.path)
        path = parsed.path
        query = urllib.parse.parse_qs(parsed.query)

        if path == "/api/ping":
            self._json({"ok": True, "app": APP_ID, "version": APP_VERSION})
            return
        if path == "/api/config":
            self._json(
                {
                    "ok": True,
                    "app_name": APP_NAME,
                    "version": APP_VERSION,
                    "default_output": self.state.default_output,
                    "ffmpeg_ready": self.state.ffmpeg_dir is not None,
                }
            )
            return
        if path.startswith("/api/job/"):
            job_id = path.rsplit("/", 1)[-1]
            snapshot = self.state.job_snapshot(job_id)
            if snapshot is None:
                self._json({"ok": False, "error": "任务不存在或已过期"}, 404)
            else:
                self._json(snapshot)
            return
        if path == "/api/thumb":
            thumb_url = (query.get("url") or [""])[0]
            try:
                data, ctype = fetch_thumbnail(self.state, thumb_url)
            except Exception as exc:
                self._json({"ok": False, "error": str(exc)}, 502)
                return
            self.send_response(200)
            self.send_header("Content-Type", ctype)
            self.send_header("Content-Length", str(len(data)))
            self.send_header("Cache-Control", "public, max-age=1800")
            self.end_headers()
            self.wfile.write(data)
            return
        if path.startswith("/api/"):
            self._json({"ok": False, "error": "接口不存在"}, 404)
            return
        super().do_GET()

    def do_POST(self) -> None:
        self.state.touch()
        parsed = urllib.parse.urlparse(self.path)
        path = parsed.path
        if path not in (
            "/api/inspect",
            "/api/download",
            "/api/cancel",
            "/api/pick-folder",
            "/api/pick-cookies",
            "/api/open-folder",
            "/api/shutdown",
        ):
            self._json({"ok": False, "error": "接口不存在"}, 404)
            return
        payload = self._read_json()
        if payload is None:
            return

        if path == "/api/inspect":
            try:
                data = inspect_url(self.state, payload.get("url"))
            except (ValueError, RuntimeError, FileNotFoundError, OSError) as exc:
                self._json({"ok": False, "error": str(exc)[:300]}, 400)
                return
            self._json({"ok": True, "data": data})
            return

        if path == "/api/download":
            try:
                job_id = self.state.start_job(payload)
            except (ValueError, FileNotFoundError, OSError) as exc:
                self._json({"ok": False, "error": str(exc)[:300]}, 400)
                return
            self._json({"ok": True, "job_id": job_id})
            return

        if path == "/api/cancel":
            try:
                self.state.cancel_job(str(payload.get("job_id") or ""))
            except ValueError as exc:
                self._json({"ok": False, "error": str(exc)}, 400)
                return
            self._json({"ok": True})
            return

        if path == "/api/pick-folder":
            initial = str(payload.get("initial") or self.state.default_output)
            try:
                chosen = pick_path("folder", initial)
            except RuntimeError as exc:
                self._json({"ok": False, "error": str(exc)}, 500)
                return
            self._json({"ok": True, "path": chosen})
            return

        if path == "/api/pick-cookies":
            downloads = str(Path.home() / "Downloads")
            initial = downloads if Path(downloads).is_dir() else str(BASE_DIR)
            try:
                chosen = pick_path("cookies", initial)
            except RuntimeError as exc:
                self._json({"ok": False, "error": str(exc)}, 500)
                return
            self._json({"ok": True, "path": chosen})
            return

        if path == "/api/open-folder":
            try:
                chosen = open_folder(payload.get("path"), self.state)
            except OSError as exc:
                self._json({"ok": False, "error": str(exc)}, 500)
                return
            self._json({"ok": True, "path": chosen})
            return

        if path == "/api/shutdown":
            self._json({"ok": True})
            threading.Thread(target=_delayed_shutdown, args=(self.server,), daemon=True).start()
            return


def _delayed_shutdown(server: BiliServer, delay: float = 0.15) -> None:
    time.sleep(delay)
    try:
        server.shutdown()
    except Exception:
        pass


def _idle_monitor(server: BiliServer, seconds: float) -> None:
    while True:
        time.sleep(30)
        state: AppState = server.state
        if (
            time.monotonic() - state.last_request > seconds
            and not state.has_running_job()
        ):
            server.shutdown()
            return


def find_existing_app(port: int) -> bool:
    try:
        with urllib.request.urlopen(
            f"http://127.0.0.1:{port}/api/ping", timeout=0.5
        ) as response:
            data = json.loads(response.read().decode("utf-8"))
            return data.get("app") == APP_ID
    except Exception:
        return False


def find_edge() -> str | None:
    env = os.environ
    candidates = [
        env.get("ProgramFiles(x86)") and Path(env["ProgramFiles(x86)"]) / "Microsoft/Edge/Application/msedge.exe",
        env.get("ProgramFiles") and Path(env["ProgramFiles"]) / "Microsoft/Edge/Application/msedge.exe",
        env.get("LOCALAPPDATA") and Path(env["LOCALAPPDATA"]) / "Microsoft/Edge/Application/msedge.exe",
        shutil.which("msedge"),
        shutil.which("microsoft-edge"),
    ]
    for candidate in candidates:
        if candidate and Path(candidate).is_file():
            return str(candidate)
    return None


def open_app_window(url: str) -> None:
    edge = find_edge()
    if not edge:
        webbrowser.open(url)
        return
    width, height, x, y = 1220, 760, 20, 30
    try:
        user32 = ctypes.windll.user32
        screen_w = user32.GetSystemMetrics(0)
        screen_h = user32.GetSystemMetrics(1)
        if screen_w > 600 and screen_h > 500:
            width = min(1240, max(900, screen_w - 40))
            height = min(840, max(620, screen_h - 100))
            x = max(0, (screen_w - width) // 2)
            y = max(0, (screen_h - height) // 2 - 20)
    except Exception:
        pass
    args = [
        edge,
        f"--app={url}",
        f"--window-size={width},{height}",
        f"--window-position={x},{y}",
        "--no-first-run",
        "--no-default-browser-check",
        "--disable-features=Translate",
    ]
    try:
        subprocess.Popen(args, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    except OSError:
        webbrowser.open(url)


def _fail_dialog(message: str) -> None:
    try:
        ctypes.windll.user32.MessageBoxW(None, message, APP_NAME, 0x10)
    except Exception:
        pass


def _emit(message: str) -> None:
    if not sys.stdout:
        return
    try:
        print(message, flush=True)
    except Exception:
        pass


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="BiliDrop 本地网页版下载器")
    parser.add_argument("--port", type=int, default=DEFAULT_PORT, help="本地端口（默认 8765）")
    parser.add_argument("--no-browser", action="store_true", help="只启动服务，不打开浏览器")
    parser.add_argument("--print-url", action="store_true", help="打印服务地址")
    parser.add_argument("--pick-dialog", nargs=3, metavar=("KIND", "INITIAL", "RESULT_FILE"), help=argparse.SUPPRESS)
    args = parser.parse_args(argv)

    if args.pick_dialog:
        kind, initial, result_file = args.pick_dialog
        try:
            chosen = pick_dialog(kind, initial)
            Path(result_file).write_text(chosen, encoding="utf-8")
        except Exception:
            return 1
        return 0

    if not WEB_DIR.is_dir() or not (WEB_DIR / "index.html").is_file():
        raise RuntimeError("找不到网页资源目录 web/，请确认项目文件完整。")

    ports: list[int] = [args.port] if args.port == 0 else [args.port + offset for offset in range(20)]
    httpd: BiliServer | None = None
    chosen_port = args.port
    for port in ports:
        if port != 0 and find_existing_app(port):
            url = f"http://127.0.0.1:{port}/"
            if args.print_url or args.no_browser:
                _emit(f"already running: {url}")
            if not args.no_browser:
                open_app_window(url)
            return 0
        state = AppState()
        try:
            httpd = BiliServer(("127.0.0.1", port), Handler, state)
        except OSError:
            continue
        chosen_port = httpd.server_address[1]
        break
    if httpd is None:
        raise RuntimeError("没有可用端口，无法启动本地网页服务。")

    url = f"http://127.0.0.1:{chosen_port}/"
    _emit(f"BiliDrop web: {url}")
    if args.print_url or args.no_browser:
        _emit(f"service_url={url}")
    if not args.no_browser:
        threading.Timer(0.25, open_app_window, args=(url,)).start()
    threading.Thread(target=_idle_monitor, args=(httpd, IDLE_EXIT_SECONDS), daemon=True).start()
    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        httpd.server_close()
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except SystemExit:
        raise
    except Exception as exc:
        if sys.stderr:
            traceback.print_exc()
        _fail_dialog(f"启动失败：{exc}")
        raise SystemExit(1)
