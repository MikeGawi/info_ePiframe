import os
import socket
from datetime import datetime
from pathlib import Path

import pytest

from epiframe.photos.model import Details, Photo
from info_ePiframe import fields
from info_ePiframe.fields import (
    KINDS,
    NUMBERS,
    address,
    cpu_temperature,
    defaults,
    frame_values,
    memory_used,
    photo_values,
    time_values,
    uptime_seconds,
    uptime_text,
)
from info_ePiframe.template import Names

NOW = datetime(2026, 12, 30, 9, 5).astimezone()


def test_time_values() -> None:
    values = time_values(NOW, "pl")
    assert values["weekday"] == Names("środa", "śr")
    assert values["month"] == Names("grudzień", "gru")
    assert (values["day"], values["month_number"], values["year"]) == (30, 12, 2026)
    assert values["week"] == 53
    assert values["day_of_year"] == 364
    assert values["time"] == NOW


def test_every_field_has_a_kind(tmp_path: Path) -> None:
    photo = Photo("a.jpg", "Local", NOW, Details())
    names = {**time_values(NOW, "en"), **frame_values(tmp_path), **photo_values(photo)}
    assert set(names) == set(KINDS)
    assert set(NUMBERS) <= set(KINDS)


def test_system_files(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    (tmp_path / "temp").write_text("48312\n")
    (tmp_path / "meminfo").write_text(
        "MemTotal:  1000 kB\nMemFree: 100 kB\nMemAvailable:  250 kB\nHugePages:\n"
    )
    (tmp_path / "uptime").write_text("93784.21 12345.00\n")
    monkeypatch.setattr(fields, "THERMAL", tmp_path / "temp")
    monkeypatch.setattr(fields, "MEMINFO", tmp_path / "meminfo")
    monkeypatch.setattr(fields, "UPTIME", tmp_path / "uptime")
    assert cpu_temperature() == 48.312
    assert memory_used() == 75
    assert uptime_seconds() == 93784.21

    values = frame_values(tmp_path)
    assert values["cpu_temp"] == 48.312
    assert values["uptime"] == "1 d 2 h"
    assert values["uptime_days"] == 1
    assert isinstance(values["disk"], float)
    assert isinstance(values["disk_free"], float)
    assert values["version"]


def test_missing_system_files(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    for name in ("THERMAL", "MEMINFO", "UPTIME"):
        monkeypatch.setattr(fields, name, tmp_path / "none")

    def no_load() -> tuple[float, float, float]:
        raise OSError("no load")

    monkeypatch.setattr(os, "getloadavg", no_load)
    values = frame_values(tmp_path / "missing")
    nothing = (
        "cpu_temp",
        "memory",
        "uptime",
        "uptime_days",
        "load5",
        "disk",
        "disk_free",
    )
    assert all(values[name] is None for name in nothing)


@pytest.mark.parametrize(
    ("seconds", "text"),
    [(59, "0 min"), (720, "12 min"), (11_100, "3 h 5 min"), (183_600, "2 d 3 h")],
)
def test_uptime_text(seconds: float, text: str) -> None:
    assert uptime_text(seconds) == text


class FakeSocket:
    def __init__(self, *_: object) -> None:
        self.target: object = None

    def __enter__(self) -> "FakeSocket":
        return self

    def __exit__(self, *_: object) -> None:
        pass

    def connect(self, target: object) -> None:
        self.target = target

    def getsockname(self) -> tuple[str, int]:
        return ("192.168.1.20", 50000)


def test_address(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(socket, "socket", FakeSocket)
    assert address() == "192.168.1.20"


def test_photo_values() -> None:
    details = Details(taken=datetime(2024, 7, 14, 9, 30), width=4032, height=3024)
    values = photo_values(Photo("/photos/2024/Tatry.jpg", "Local", NOW, details))
    assert values["photo_name"] == "Tatry.jpg"
    assert values["photo_source"] == "Local"
    assert values["photo_size"] == "4032\u00d73024"
    assert isinstance(values["photo_taken"], datetime)


def test_photo_without_details() -> None:
    values = photo_values(Photo("id-1", "Immich", NOW))
    assert values["photo_taken"] is None
    assert values["photo_size"] is None
    assert photo_values(None) == {}


def test_defaults() -> None:
    taken = datetime(2024, 7, 14).astimezone()
    values = {
        **time_values(NOW, "en"),
        "load5": 0.456,
        "photo_taken": taken,
        "hostname": "frame",
        "ip": None,
    }
    texts = defaults(values, "en")
    assert texts["time"] == "9:05"
    assert texts["date"] == "30 December"
    assert texts["photo_taken"] == "14 July 2024"
    assert texts["load5"] == "0.46"
    assert texts["weekday"] == "Wednesday"
    assert "hostname" not in texts  # a text as it is
    assert "day" not in texts
