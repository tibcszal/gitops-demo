import os
import subprocess
import tempfile
import unittest
from pathlib import Path

from check_release import DEV, PROD, problems


class ReleaseRulesTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.addCleanup(os.chdir, os.getcwd())
        os.chdir(tmp.name)
        self.git("init", "-q", "-b", "main")
        self.commit(app="one", dev="1.0.0", prod="1.0.0")
        self.git("switch", "-q", "-c", "change")

    def git(self, *args):
        subprocess.run(
            ["git", "-c", "user.name=t", "-c", "user.email=t@example.com",
             "-c", "commit.gpgsign=false", *args],
            check=True,
        )

    def commit(self, app=None, dev=None, prod=None):
        files = {
            "app/kpi/page.py": app,
            DEV: dev and f"images:\n  - newTag: {dev}\n",
            PROD: prod and f"images:\n  - newTag: {prod}\n",
        }
        for path, text in files.items():
            if text:
                Path(path).parent.mkdir(parents=True, exist_ok=True)
                Path(path).write_text(text)
        self.git("add", "-A")
        self.git("commit", "-q", "-m", "change")

    def merge(self):
        self.git("branch", "-f", "main", "change")

    def test_app_change_with_a_new_dev_version(self):
        self.commit(app="two", dev="1.1.0")
        self.assertEqual(problems("main"), [])

    def test_app_change_without_a_new_version(self):
        self.commit(app="two")
        self.assertIn("dev has no new version", problems("main")[0])

    def test_app_change_that_reuses_an_old_version(self):
        self.commit(app="two", dev="1.1.0")
        self.merge()
        self.commit(app="three", dev="1.0.0")
        self.assertEqual(len(problems("main")), 1)

    def test_prod_gets_what_dev_runs(self):
        self.commit(app="two", dev="1.1.0")
        self.merge()
        self.commit(prod="1.1.0")
        self.assertEqual(problems("main"), [])

    def test_prod_cannot_skip_dev(self):
        self.commit(prod="1.1.0")
        self.assertIn("Release it to dev first", problems("main")[0])

    def test_dev_and_prod_cannot_change_together(self):
        self.commit(app="two", dev="1.1.0", prod="1.1.0")
        self.assertIn("Release it to dev first", problems("main")[0])

    def test_prod_can_go_back(self):
        self.commit(app="two", dev="1.1.0")
        self.merge()
        self.commit(prod="1.1.0")
        self.merge()
        self.commit(prod="1.0.0")
        self.assertEqual(problems("main"), [])


if __name__ == "__main__":
    unittest.main()
