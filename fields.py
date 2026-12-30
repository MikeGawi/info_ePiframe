"""The fields of the template and their values.

- the time: ``time``, ``date``, ``weekday``, ``day``, ``month``, ``month_number``,
  ``year``, ``week`` (ISO), ``day_of_year``;
- the frame: ``hostname``, ``ip``, ``version`` (of ePiframe), ``uptime``,
  ``uptime_days``, ``load1``, ``load5``, ``load15``, ``cpu_temp`` (°C),
  ``memory`` (% used), ``disk`` (% used), ``disk_free`` (GB);
- the photo on the frame: ``photo_taken``, ``photo_name``, ``photo_source``,
  ``photo_size``.

The values are read when the tile is drawn (and again at the refresh, to know
whether the text changed). A value that can't be read is ``None`` (a dash).
"""

import os
import shutil
import socket
from collections.abc import Callable
from datetime import datetime
from pathlib import Path, PurePosixPath
from typing import TypeVar

from epiframe.photos.model import Photo
from epiframe.tiles import names
from epiframe.version import VERSION

from .template import Kind, Names, Value

KINDS = {
    "time": Kind.MOMENT,
    "date": Kind.MOMENT,
    "weekday": Kind.TEXT,
    "day": Kind.WHOLE,
    "month": Kind.TEXT,
    "month_number": Kind.WHOLE,
    "year": Kind.WHOLE,
    "week": Kind.WHOLE,
    "day_of_year": Kind.WHOLE,
    "hostname": Kind.TEXT,
    "ip": Kind.TEXT,
    "version": Kind.TEXT,
    "uptime": Kind.TEXT,
    "uptime_days": Kind.WHOLE,
    "load1": Kind.NUMBER,
    "load5": Kind.NUMBER,
    "load15": Kind.NUMBER,
    "cpu_temp": Kind.NUMBER,
    "memory": Kind.NUMBER,
    "disk": Kind.NUMBER,
    "disk_free": Kind.NUMBER,
    "photo_taken": Kind.MOMENT,
    "photo_name": Kind.TEXT,
    "photo_source": Kind.TEXT,
    "photo_size": Kind.TEXT,
}
NUMBERS = {  # the format of a number without one
    "load1": ".2f",
    "load5": ".2f",
    "load15": ".2f",
    "cpu_temp": ".0f",
    "memory": ".0f",
    "disk": ".0f",
    "disk_free": ".1f",
}
THERMAL = Path("/sys/class/thermal/thermal_zone0/temp")
MEMINFO = Path("/proc/meminfo")
UPTIME = Path("/proc/uptime")
T = TypeVar("T")
GIGABYTE = 1024**3
NOWHERE = ("10.254.254.254", 1)  # a private address: no packet is sent


def time_values(now: datetime, language: str) -> dict[str, Value]:
    day = now.date()
    return {
        "time": now,
        "date": now,
        "weekday": Names(
            names.day_name(day, language), names.day_name(day, language, short=True)
        ),
        "day": day.day,
        "month": Names(
            names.month_name(day, language), names.month_name(day, language, short=True)
        ),
        "month_number": day.month,
        "year": day.year,
        "week": day.isocalendar().week,
        "day_of_year": day.timetuple().tm_yday,
    }


def _read(reader: Callable[[], T]) -> T | None:
    """The value of ``reader``; ``None`` when it can't be read."""
    try:
        return reader()
    except (OSError, ValueError, IndexError, KeyError):
        return None


def cpu_temperature() -> float:
    return int(THERMAL.read_text().split()[0]) / 1000


def memory_used() -> float:
    """The memory in use, in percent of all."""
    info = {
        line.split(":")[0]: int(line.split()[1])
        for line in MEMINFO.read_text().splitlines()
        if ":" in line and len(line.split()) > 1
    }
    return 100 * (1 - info["MemAvailable"] / info["MemTotal"])


def uptime_seconds() -> float:
    return float(UPTIME.read_text().split()[0])


def uptime_text(seconds: float) -> str:
    """``2 d 3 h``, ``3 h 5 min``, ``12 min``."""
    minutes = int(seconds // 60)
    days, hours, minutes = minutes // 1440, minutes // 60 % 24, minutes % 60
    if days:
        return f"{days} d {hours} h"
    return f"{hours} h {minutes} min" if hours else f"{minutes} min"


def address() -> str:
    """The address of the frame in its network (of the default route)."""
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as udp:
        udp.connect(NOWHERE)
        return str(udp.getsockname()[0])


def frame_values(folder: Path) -> dict[str, Value]:
    """The values of the frame (``folder``: where the disk is measured)."""
    loads: tuple[float | None, ...] = _read(os.getloadavg) or (None, None, None)
    seconds = _read(uptime_seconds)
    usage = _read(lambda: shutil.disk_usage(folder))
    return {
        "hostname": socket.gethostname(),
        "ip": _read(address),
        "version": VERSION,
        "uptime": uptime_text(seconds) if seconds is not None else None,
        "uptime_days": int(seconds // 86400) if seconds is not None else None,
        "load1": loads[0],
        "load5": loads[1],
        "load15": loads[2],
        "cpu_temp": _read(cpu_temperature),
        "memory": _read(memory_used),
        "disk": 100 * usage.used / usage.total if usage else None,
        "disk_free": usage.free / GIGABYTE if usage else None,
    }


def photo_values(photo: Photo | None) -> dict[str, Value]:
    if photo is None:
        return {}
    details = photo.details
    size = None
    if details is not None and details.width and details.height:
        size = f"{details.width}\u00d7{details.height}"
    return {
        "photo_taken": details.taken if details is not None else None,
        "photo_name": PurePosixPath(photo.id).name,
        "photo_source": photo.source,
        "photo_size": size,
    }


def defaults(values: dict[str, Value], language: str) -> dict[str, str]:
    """The texts of the fields without a format."""
    texts = {name: _default(name, value, language) for name, value in values.items()}
    return {name: text for name, text in texts.items() if text is not None}


def _default(name: str, value: Value, language: str) -> str | None:
    if name in NUMBERS and isinstance(value, float | int):
        return format(value, NUMBERS[name])
    if isinstance(value, datetime):
        return _moment(name, value, language)
    return value.full if isinstance(value, Names) else None


def _moment(name: str, value: datetime, language: str) -> str:
    """``16:53``, ``30 grudnia``; the day a photo was taken with its year."""
    if name == "time":
        return names.time_text(value)
    day = names.date_text(value.date(), language)
    return f"{day} {value.year}" if name == "photo_taken" else day
