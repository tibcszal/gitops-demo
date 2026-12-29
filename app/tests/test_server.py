import csv
import io
import os
import threading
import unittest
from http.client import HTTPConnection
from http.server import ThreadingHTTPServer
from unittest import mock

from kpi.server import Handler, Server


class QuietHandler(Handler):
    def log_message(self, *args):
        pass


class ServerTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.server = ThreadingHTTPServer(("127.0.0.1", 0), QuietHandler)
        threading.Thread(target=cls.server.serve_forever, daemon=True).start()

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.server.server_close()

    def get(self, path):
        conn = HTTPConnection("127.0.0.1", self.server.server_port, timeout=5)
        self.addCleanup(conn.close)
        conn.request("GET", path)
        res = conn.getresponse()
        return res, res.read().decode()

    def test_page_shows_environment_and_version(self):
        with mock.patch.dict(os.environ, {"APP_ENV": "dev", "APP_VERSION": "1.2.3"}):
            res, body = self.get("/")
        self.assertEqual(res.status, 200)
        self.assertIn('class="env env-dev">dev<', body)
        self.assertIn("1.2.3", body)
        self.assertIn("Sample data, not real servers.", body)

    def test_settings_are_escaped(self):
        with mock.patch.dict(os.environ, {"APP_VERSION": "<script>x</script>"}):
            _, body = self.get("/")
        self.assertNotIn("<script>x", body)

    def test_csv_has_every_server(self):
        res, body = self.get("/servers.csv")
        self.assertIn("servers-2026-12-28.csv", res.getheader("Content-Disposition"))
        self.assertEqual(len(list(csv.DictReader(io.StringIO(body)))), 16)

    def test_bad_data_fails_readiness_but_not_liveness(self):
        with mock.patch.dict(os.environ, {"DATA_DIR": "/does/not/exist"}):
            self.assertEqual(self.get("/readyz")[0].status, 503)
            self.assertEqual(self.get("/")[0].status, 503)
            self.assertEqual(self.get("/healthz")[0].status, 200)
        self.assertEqual(self.get("/readyz")[0].status, 200)

    def test_static_files(self):
        self.assertEqual(self.get("/static/style.css")[0].status, 200)
        self.assertEqual(self.get("/static/chart.js")[0].status, 200)

    def test_other_paths_are_not_found(self):
        for path in ("/nope", "/static/../server.py", "/static/"):
            self.assertEqual(self.get(path)[0].status, 404)


class StartTest(unittest.TestCase):
    def test_start_does_not_wait_for_dns(self):
        with mock.patch("socket.getfqdn", side_effect=AssertionError("DNS lookup")):
            Server(("", 0), Handler).server_close()
