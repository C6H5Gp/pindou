# -*- coding: utf-8 -*-
"""网页服务测试：起在随机端口，用 urllib 打接口。"""
import base64
import json
import sys
import threading
import unittest
import urllib.error
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from pindou.web.app import create_server  # noqa: E402


class WebTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = ROOT / "out" / "web_test"
        cls.httpd = create_server("127.0.0.1", 0, cls.tmp)
        cls.port = cls.httpd.server_address[1]
        cls.base = f"http://127.0.0.1:{cls.port}"
        threading.Thread(target=cls.httpd.serve_forever, daemon=True).start()

    @classmethod
    def tearDownClass(cls):
        cls.httpd.shutdown()
        cls.httpd.server_close()

    # ---------------- helpers
    def get(self, path, raw=False):
        with urllib.request.urlopen(self.base + path, timeout=60) as res:
            body = res.read()
            return res.status, (body if raw else json.loads(body)), res.headers

    def post(self, path, payload):
        req = urllib.request.Request(
            self.base + path,
            data=json.dumps(payload).encode("utf-8"),
            headers={"Content-Type": "application/json"},
        )
        with urllib.request.urlopen(req, timeout=180) as res:
            return res.status, json.loads(res.read())

    def expect_error(self, path, payload, status=400):
        req = urllib.request.Request(
            self.base + path,
            data=json.dumps(payload).encode("utf-8"),
            headers={"Content-Type": "application/json"},
        )
        with self.assertRaises(urllib.error.HTTPError) as ctx:
            urllib.request.urlopen(req, timeout=60)
        self.assertEqual(ctx.exception.code, status)
        body = json.loads(ctx.exception.read())
        self.assertIn("error", body)

    # ---------------- cases
    def test_health(self):
        status, data, _ = self.get("/api/health")
        self.assertEqual(status, 200)
        self.assertTrue(data["ok"])

    def test_index_page(self):
        status, body, headers = self.get("/", raw=True)
        self.assertEqual(status, 200)
        self.assertIn("text/html", headers["Content-Type"])
        self.assertIn("拼豆图纸".encode(), body)

    def test_presets_and_thumb(self):
        _, data, _ = self.get("/api/presets")
        files = {p["file"] for p in data["presets"]}
        self.assertIn("cat_100.txt", files)
        self.assertIn("penguin_50.txt", files)
        thumb = data["presets"][0]["thumb"]
        status, body, headers = self.get(thumb, raw=True)
        self.assertEqual(status, 200)
        self.assertEqual(headers["Content-Type"], "image/png")
        self.assertTrue(body.startswith(b"\x89PNG"))

    def test_brands(self):
        _, data, _ = self.get("/api/brands")
        self.assertIn("MARD", data["brands"])
        self.assertEqual(data["default"], "MARD")

    def test_generate_preset_cat(self):
        status, data = self.post("/api/generate", {
            "source": {"type": "preset", "preset": "cat_100.txt"},
            "size": "100", "tile": 50, "title": "cat-test",
        })
        self.assertEqual(status, 200)
        self.assertEqual(data["total"], 7663)
        self.assertEqual(len(data["tiles"]), 4)
        self.assertGreaterEqual(len(data["colors"]), 8)

        job = data["job"]
        _, png, headers = self.get(f"/files/{job}/chart.png", raw=True)
        self.assertTrue(png.startswith(b"\x89PNG"))
        self.assertEqual(headers["Content-Type"], "image/png")

        _, csv, _ = self.get(f"/files/{job}/codes.csv", raw=True)
        text = csv.decode("utf-8-sig")
        self.assertTrue(text.startswith("色号,颜色,HEX"))
        self.assertIn("合计", text)

    def test_generate_from_upload(self):
        raw = (ROOT / "tests" / "fixtures" / "penguin_50.png").read_bytes()
        data_url = "data:image/png;base64," + base64.b64encode(raw).decode()
        status, data = self.post("/api/generate", {
            "source": {"type": "upload"}, "image": data_url,
            "size": "40", "colors": 8, "tile": 0, "title": "upload-test",
        })
        self.assertEqual(status, 200)
        self.assertEqual(data["size"], "40x40")
        self.assertFalse(data["tiles"])
        self.assertLessEqual(len(data["colors"]), 8)

    def test_bad_inputs(self):
        self.expect_error("/api/generate", {"source": {"type": "preset", "preset": "nope.txt"}})
        self.expect_error("/api/generate", {
            "source": {"type": "preset", "preset": "cat_100.txt"}, "size": "500"})
        self.expect_error("/api/generate", {
            "source": {"type": "upload"}, "image": "data:image/png;base64,AAAA"})
        self.expect_error("/api/generate", {
            "source": {"type": "preset", "preset": "cat_100.txt"}, "tile": 5})

    def test_path_traversal_blocked(self):
        with self.assertRaises(urllib.error.HTTPError) as ctx:
            urllib.request.urlopen(self.base + "/files/../pindou/grid.py", timeout=30)
        self.assertIn(ctx.exception.code, (403, 404))


if __name__ == "__main__":
    unittest.main()
