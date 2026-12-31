# -*- coding: utf-8 -*-
"""下载器的离线单元测试：链接校验、命令构造、进度解析。"""

from __future__ import annotations

import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import bili_downloader as bd


class UrlTests(unittest.TestCase):
    def test_bvid_is_expanded(self):
        self.assertEqual(
            bd.normalize_bilibili_url("BV1i12rz1ESi"),
            "https://www.bilibili.com/video/BV1i12rz1ESi/",
        )

    def test_av_is_expanded(self):
        self.assertEqual(
            bd.normalize_bilibili_url("av170001"),
            "https://www.bilibili.com/video/av170001/",
        )

    def test_share_text_extracts_url(self):
        text = "【今年杜王町的冬天格外的冷呢！】 https://www.bilibili.com/video/BV1i12rz1ESi/?share_source=copy 复制打开"
        self.assertEqual(
            bd.normalize_bilibili_url(text),
            "https://www.bilibili.com/video/BV1i12rz1ESi/?share_source=copy",
        )

    def test_short_links_and_mobile(self):
        self.assertEqual(bd.normalize_bilibili_url("https://b23.tv/abc123"), "https://b23.tv/abc123")
        self.assertEqual(
            bd.normalize_bilibili_url("https://m.bilibili.com/video/BV1i12rz1ESi"),
            "https://m.bilibili.com/video/BV1i12rz1ESi",
        )

    def test_trailing_chinese_punctuation_is_trimmed(self):
        self.assertEqual(
            bd.normalize_bilibili_url("看这个 https://b23.tv/abc123，"),
            "https://b23.tv/abc123",
        )

    def test_rejects_non_bilibili(self):
        with self.assertRaises(ValueError):
            bd.normalize_bilibili_url("https://example.com/video/BV1i12rz1ESi")
        with self.assertRaises(ValueError):
            bd.normalize_bilibili_url("https://notbilibili.com/video/BV1i12rz1ESi")
        with self.assertRaises(ValueError):
            bd.normalize_bilibili_url("javascript:alert(1)")
        with self.assertRaises(ValueError):
            bd.normalize_bilibili_url("")

    def test_rejects_bilibili_homepage(self):
        with self.assertRaises(ValueError):
            bd.normalize_bilibili_url("https://www.bilibili.com/")


class CommandTests(unittest.TestCase):
    URL = "https://www.bilibili.com/video/BV1i12rz1ESi/"

    def test_defaults_without_ffmpeg(self):
        with tempfile.TemporaryDirectory() as tmp:
            cmd = bd.build_command(self.URL, tmp)
            self.assertEqual(cmd[0], str(bd.YTDLP))
            self.assertEqual(cmd[-2:], ["--", self.URL])
            self.assertIn("--no-playlist", cmd)
            self.assertNotIn("--yes-playlist", cmd)
            self.assertIn("best[ext=mp4]/best", cmd)
            self.assertNotIn("--merge-output-format", cmd)
            self.assertNotIn("--cookies", cmd)
            self.assertIn("--progress-template", cmd)

    def test_ffmpeg_cookies_and_all_parts(self):
        with tempfile.TemporaryDirectory() as tmp:
            cookie = Path(tmp) / "cookies.txt"
            cookie.write_text("# Netscape HTTP Cookie File\n", encoding="utf-8")
            cmd = bd.build_command(self.URL, tmp, all_parts=True, cookies=str(cookie), ffmpeg_dir=tmp)
            self.assertIn("--ffmpeg-location", cmd)
            self.assertIn(bd.VIDEO_FORMAT, cmd)
            self.assertIn("--merge-output-format", cmd)
            self.assertIn("mp4", cmd)
            self.assertIn("--yes-playlist", cmd)
            self.assertIn("--cookies", cmd)
            self.assertIn(str(cookie.resolve()), cmd)

    def test_missing_cookie_raises(self):
        with tempfile.TemporaryDirectory() as tmp:
            with self.assertRaises(FileNotFoundError):
                bd.build_command(self.URL, tmp, cookies=str(Path(tmp) / "missing.txt"))


class ProgressTests(unittest.TestCase):
    def test_known_total(self):
        info = bd.parse_progress_line("PROGRESS|1048576|2097152|NA|524288|2.0")
        self.assertIsNotNone(info)
        self.assertAlmostEqual(info["percent"], 50.0)
        self.assertEqual(info["total"], 2097152)
        self.assertEqual(info["speed"], 524288)
        self.assertEqual(info["eta"], 2.0)

    def test_estimate_total(self):
        info = bd.parse_progress_line("PROGRESS|1024|NA|4096|NA|NA")
        self.assertAlmostEqual(info["percent"], 25.0)
        self.assertIsNone(info["speed"])
        self.assertIsNone(info["eta"])

    def test_unknown_total(self):
        info = bd.parse_progress_line("PROGRESS|1024|NA|NA|NA|NA")
        self.assertIsNotNone(info)
        self.assertIsNone(info["percent"])
        self.assertIn("已接收", bd.format_progress(info))

    def test_invalid_lines(self):
        self.assertIsNone(bd.parse_progress_line("[download] 10% of 1 MiB"))
        self.assertIsNone(bd.parse_progress_line("PROGRESS|NA|NA|NA|NA|NA"))
        self.assertIsNone(bd.parse_progress_line("PROGRESS|1|2"))

    def test_eta_format(self):
        self.assertEqual(bd.format_eta(5), "0:05")
        self.assertEqual(bd.format_eta(65), "1:05")
        self.assertEqual(bd.format_eta(3665), "1:01:05")


if __name__ == "__main__":
    unittest.main(verbosity=2)
