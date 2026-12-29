import tempfile
import unittest
from datetime import date
from pathlib import Path

from kpi.report import DATA_DIR, DataError, load_report


def write_data(folder, servers, incidents="", patching="2026-12-28,1,2\n"):
    folder = Path(folder)
    (folder / "servers.csv").write_text(
        "server,role,os,last_patched,downtime_minutes\n" + servers
    )
    (folder / "incidents.csv").write_text("id,server,priority,opened,summary\n" + incidents)
    (folder / "patching.csv").write_text("date,patched,total\n" + patching)
    return folder


class ReportTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.folder = tmp.name

    def test_server_is_overdue_after_30_days(self):
        write_data(self.folder, "a,Web,Linux,2026-11-28,0\nb,Web,Linux,2026-11-27,0\n")
        report = load_report(self.folder)
        self.assertEqual([s.patch_overdue for s in report.servers], [False, True])
        self.assertEqual(report.patched_count, 1)
        self.assertEqual(report.patched_percent, 50.0)

    def test_uptime_is_averaged_over_the_fleet(self):
        # 432 of the 43,200 minutes in 30 days is 1% down on one of two servers.
        write_data(self.folder, "a,Web,Linux,2026-12-20,432\nb,Web,Linux,2026-12-20,0\n",
                   patching="2026-12-28,2,2\n")
        self.assertAlmostEqual(load_report(self.folder).uptime_percent, 99.5)

    def test_oldest_incident_age(self):
        write_data(
            self.folder,
            "a,Web,Linux,2026-12-20,0\nb,Web,Linux,2026-11-01,0\n",
            "INC-1,a,P3,2026-12-27,x\nINC-2,b,P2,2026-12-18,y\n",
        )
        self.assertEqual(load_report(self.folder).oldest_incident_days, 10)

    def test_no_incidents(self):
        write_data(self.folder, "a,Web,Linux,2026-12-20,0\nb,Web,Linux,2026-11-01,0\n")
        self.assertIsNone(load_report(self.folder).oldest_incident_days)

    def test_missing_folder_is_a_data_error(self):
        with self.assertRaises(DataError):
            load_report("/does/not/exist")

    def test_bad_number_is_a_data_error(self):
        write_data(self.folder, "a,Web,Linux,2026-12-20,lots\n")
        with self.assertRaises(DataError):
            load_report(self.folder)

    def test_history_must_agree_with_the_server_list(self):
        write_data(self.folder, "a,Web,Linux,2026-12-20,0\n", patching="2026-12-28,0,1\n")
        with self.assertRaises(DataError):
            load_report(self.folder)


class SampleDataTest(unittest.TestCase):
    def test_sample_data_loads(self):
        report = load_report(DATA_DIR)
        self.assertEqual(report.as_of, date(2026, 12, 28))
        self.assertEqual(len(report.history), 30)

    def test_incidents_point_at_known_servers(self):
        report = load_report(DATA_DIR)
        names = {s.name for s in report.servers}
        self.assertTrue({i.server for i in report.incidents} <= names)
