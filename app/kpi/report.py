"""Reads the CSV files and works out the figures on the page."""

import csv
from dataclasses import dataclass
from datetime import date
from pathlib import Path

DATA_DIR = Path(__file__).parent / "data"

PERIOD_DAYS = 30
PATCH_WINDOW_DAYS = 30
PATCH_TARGET_PERCENT = 95
UPTIME_TARGET_PERCENT = 99.9


class DataError(Exception):
    """The data is missing or wrong, so the report cannot be trusted."""


@dataclass(frozen=True)
class Server:
    name: str
    role: str
    os: str
    last_patched: date
    downtime_minutes: int
    patch_overdue: bool


@dataclass(frozen=True)
class Incident:
    id: str
    server: str
    priority: str
    opened: date
    summary: str
    age_days: int


@dataclass(frozen=True)
class PatchDay:
    day: date
    patched: int
    total: int

    @property
    def percent(self):
        return 100 * self.patched / self.total


@dataclass(frozen=True)
class Report:
    servers: list
    incidents: list
    history: list

    @property
    def as_of(self):
        return self.history[-1].day

    @property
    def patched_count(self):
        return sum(not s.patch_overdue for s in self.servers)

    @property
    def patched_percent(self):
        return 100 * self.patched_count / len(self.servers)

    @property
    def downtime_minutes(self):
        return sum(s.downtime_minutes for s in self.servers)

    @property
    def uptime_percent(self):
        possible = len(self.servers) * PERIOD_DAYS * 24 * 60
        return 100 * (1 - self.downtime_minutes / possible)

    @property
    def oldest_incident_days(self):
        return max((i.age_days for i in self.incidents), default=None)


def _rows(path):
    with open(path, newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def load_report(folder=DATA_DIR):
    folder = Path(folder)
    try:
        history = [
            PatchDay(date.fromisoformat(r["date"]), int(r["patched"]), int(r["total"]))
            for r in _rows(folder / "patching.csv")
        ]
        if not history:
            raise DataError("patching.csv has no rows")
        as_of = history[-1].day

        servers = []
        for r in _rows(folder / "servers.csv"):
            patched = date.fromisoformat(r["last_patched"])
            servers.append(
                Server(
                    name=r["server"],
                    role=r["role"],
                    os=r["os"],
                    last_patched=patched,
                    downtime_minutes=int(r["downtime_minutes"]),
                    patch_overdue=(as_of - patched).days > PATCH_WINDOW_DAYS,
                )
            )

        incidents = []
        for r in _rows(folder / "incidents.csv"):
            opened = date.fromisoformat(r["opened"])
            incidents.append(
                Incident(
                    id=r["id"],
                    server=r["server"],
                    priority=r["priority"],
                    opened=opened,
                    summary=r["summary"],
                    age_days=(as_of - opened).days,
                )
            )
    except (OSError, KeyError, TypeError, ValueError) as e:
        raise DataError(f"cannot read data in {folder}: {e}") from e

    report = Report(servers, incidents, history)
    last = history[-1]
    if (last.patched, last.total) != (report.patched_count, len(servers)):
        raise DataError("patching.csv does not agree with servers.csv")
    return report
