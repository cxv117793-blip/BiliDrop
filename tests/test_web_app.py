# -*- coding: utf-8 -*-
"""本地网页服务的离线单元测试：信息摘要与图片域名校验。"""

from __future__ import annotations

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import web_app as wa


class SummarizeInfoTests(unittest.TestCase):
    def test_single_video(self):
        raw = {
            "id": "BV1test",
            "title": "测试视频",
            "uploader": "测试UP",
            "duration": 90,
            "thumbnail": "//i0.hdslb.com/cover.jpg",
        }
        data = wa.summarize_info(raw)
        self.assertEqual(data["title"], "测试视频")
        self.assertEqual(data["uploader"], "测试UP")
        self.assertEqual(data["duration"], "1:30")
        self.assertFalse(data["is_multi"])
        self.assertEqual(data["parts_count"], 1)
        self.assertTrue(data["cover_url"].startswith("/api/thumb?url=https%3A%2F%2Fi0.hdslb.com%2Fcover.jpg"))

    def test_playlist_uses_first_entry_and_playlist_count(self):
        raw = {
            "_type": "playlist",
            "title": "合集标题",
            "playlist_count": 3,
            "entries": [
                {"id": "p1", "title": "第一集", "uploader": "UP", "duration": 65, "thumbnail": "https://i0.hdslb.com/a.jpg"},
                {"id": "p2", "title": "第二集", "uploader": "UP", "duration": 70},
            ],
        }
        data = wa.summarize_info(raw)
        self.assertEqual(data["title"], "第一集")
        self.assertEqual(data["duration"], "1:05")
        self.assertTrue(data["is_multi"])
        self.assertEqual(data["parts_count"], 3)

    def test_missing_thumbnail_is_none(self):
        data = wa.summarize_info({"title": "无封面", "duration": 7.9})
        self.assertIsNone(data["cover_url"])
        self.assertEqual(data["duration"], "0:07")
        self.assertEqual(data["uploader"], "")


class ThumbnailAndErrorTests(unittest.TestCase):
    def test_thumbnail_hosts(self):
        for host in ("i0.hdslb.com", "x.bilibili.com", "a.biliimg.com"):
            self.assertTrue(wa._allowed_thumb_host(host), host)
        for host in ("hdslb.com", "evil.com", "hdslb.com.evil.com", ""):
            self.assertFalse(wa._allowed_thumb_host(host), host)

    def test_last_error_line_prefers_error_marker(self):
        err = "WARNING: first line\nERROR: [BiliBili] 稿件不可见\nWARNING: tail\n"
        self.assertEqual(wa.last_error_line(err), "[BiliBili] 稿件不可见")
        self.assertEqual(wa.last_error_line("plain failure\n"), "plain failure")


if __name__ == "__main__":
    unittest.main(verbosity=2)
