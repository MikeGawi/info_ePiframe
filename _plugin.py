"""Info_ePiframe: texts from a template of fields in ePiframe tiles (ePiframe
2.7+).

Each tile has its own template (a setting of the tile on the *Tiles* page),
e.g. ``{weekday:capital}, {date}`` and ``{time}`` on the next line, or
``{hostname} {ip}`` and ``load {load5}``: the fields are in ``fields.py``, the
syntax in ``template.py``. The text is drawn as big as it fits.

The tiles are drawn at every photo change. With ``refresh_minutes`` the
templates are filled again so often (:meth:`Plugin.refresh`) and a changed
text (the time, the load) is put on the photo without a new photo, within the
working hours, not more often than ``overlay_interval`` of ePiframe: on
e-Paper choose it with care (every refresh is a refresh of the panel).
The drawing runs in another process than the refresh: the texts drawn last and
the photo they were drawn for are kept in ``shown.json``.
"""

import json
from datetime import datetime, timedelta
from pathlib import Path
from typing import TYPE_CHECKING, Any

from epiframe import fonts
from epiframe.config.property import ConfigProperty, PropertyType
from epiframe.core.files import write_text_atomic
from epiframe.plugins.base import Plugin as PluginBase
from epiframe.plugins.schedule import Schedule
from epiframe.tiles.model import Tile, TileKind, TileOption, TileSize
from epiframe.tiles.paint import MIN_TEXT, SPACING, Painter, shorten

from .fields import KINDS, defaults, frame_values, photo_values, time_values
from .template import Value, parse, render

if TYPE_CHECKING:
    from epiframe.service.frame import Frame

SHOWN_FILE = "shown.json"
KEPT = 20  # the texts kept (one for each template of a placed tile)
ALL = (TileSize.SMALL, TileSize.WIDE, TileSize.LARGE, TileSize.STRIP, TileSize.CELLS)
DEFAULT = "{weekday:capital}, {date}\n{time}"
ANCHORS = {"left": "l", "center": "m", "right": "r"}


def _now() -> datetime:
    return datetime.now().astimezone()


def check_template(value: str) -> None:
    """Raise ``ValueError`` saying what is wrong with a template."""
    parse(value, KINDS)


KIND = TileKind(
    "text",
    "Text",
    ALL,
    (
        TileOption(
            "template",
            "Template",
            DEFAULT,
            lines=True,
            help="fields like {time}, {date}, {weekday:short}, {load5:.1f}, {ip}: "
            "see the README of the plugin",
            check=check_template,
        ),
        TileOption("align", "Align", "center", tuple(ANCHORS)),
        TileOption("bold", "Bold", "first", ("first", "all", "none")),
    ),
)


def fill(
    template: str, now: datetime, language: str, photo: dict[str, Value], folder: Path
) -> str:
    """The text of ``template`` at ``now``."""
    values = {**time_values(now, language), **frame_values(folder), **photo}
    return render(parse(template, KINDS), values, defaults(values, language))


class Plugin(PluginBase):
    name = "Info"
    author = "MikeGawi"
    description = (
        "Texts from a template of fields (time, date, the frame, the photo) in tiles"
    )
    site = "https://github.com/MikeGawi/info_ePiframe"
    info = "No external service, LGPL-2.1"
    requires = "2.7"  # kinds of tile

    def settings(self) -> list[ConfigProperty]:
        return [
            *super().settings(),  # is_enabled
            ConfigProperty("refresh_minutes", PropertyType.INTEGER, min_value=0),
        ]

    @property
    def refresh_minutes(self) -> int:
        return self.config.getint("refresh_minutes")

    def schedule(self) -> Schedule | None:
        minutes = self.refresh_minutes
        return Schedule(every=timedelta(minutes=minutes)) if minutes else None

    # ------------------------------------------------------------ the shown

    def _shown(self) -> dict[str, Any]:
        """``texts``: the text by the language and the template; ``photo``: the
        values of the photo they were drawn for."""
        try:
            content = json.loads((self.path / SHOWN_FILE).read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return {"texts": {}, "photo": {}}
        if not isinstance(content, dict):
            return {"texts": {}, "photo": {}}
        return {
            "texts": dict(content.get("texts", {})),
            "photo": dict(content.get("photo", {})),
        }

    def _keep(self, key: str, text: str, photo: dict[str, Value]) -> None:
        shown = self._shown()
        texts = {
            key: text,
            **{old: kept for old, kept in shown["texts"].items() if old != key},
        }
        saved = {
            name: value.isoformat() if isinstance(value, datetime) else value
            for name, value in photo.items()
        }
        content = {"texts": dict(list(texts.items())[:KEPT]), "photo": saved}
        write_text_atomic(
            self.path / SHOWN_FILE, json.dumps(content, ensure_ascii=False)
        )

    def refresh(self, frame: "Frame") -> bool:
        """Fill the shown templates again: whether a text changed."""
        shown = self._shown()
        photo = _photo(shown["photo"])
        now = _now()
        for key, text in shown["texts"].items():
            language, _, template = key.partition("\n")
            if fill(template, now, language, photo, self.path) != text:
                return True
        return False

    # ------------------------------------------------------------------ tile

    def tile_kinds(self) -> list[TileKind]:
        return [KIND]

    def draw_tile(self, tile: Tile) -> None:
        template = tile.settings.get("template", DEFAULT)
        photo = photo_values(tile.photo)
        text = fill(template, _now(), tile.language, photo, self.path)
        self._keep(f"{tile.language}\n{template}", text, photo)
        draw_text(
            tile,
            text,
            tile.settings.get("align", "center"),
            tile.settings.get("bold", "first"),
        )


def _photo(saved: dict[str, Any]) -> dict[str, Value]:
    """The kept values of the photo (its time back from the text)."""
    values: dict[str, Value] = dict(saved)
    taken = saved.get("photo_taken")
    if isinstance(taken, str):
        values["photo_taken"] = datetime.fromisoformat(taken)
    return values


def draw_text(tile: Tile, text: str, align: str, bold: str) -> None:
    """The lines of ``text`` as big as they fit (one size), in the middle."""
    painter = Painter(tile)
    painter.card()
    left, top, right, bottom = painter.inner
    lines = text.split("\n")
    weights = [
        bold == "all" or (bold == "first" and number == 0)
        for number in range(len(lines))
    ]
    size = _size(lines, weights, right - left, bottom - top)
    step = round(size * (1 + SPACING))
    start = top + (bottom - top - (step * (len(lines) - 1) + size)) / 2
    x = {"left": left, "center": (left + right) / 2, "right": right}[align]
    for number, (line, heavy) in enumerate(zip(lines, weights, strict=True)):
        font = fonts.text_font(size, heavy)
        place = (x, start + number * step)
        painter.text(
            place,
            shorten(line, font, right - left),
            size,
            bold=heavy,
            anchor=f"{ANCHORS[align]}a",
        )


def _size(lines: list[str], weights: list[bool], width: int, height: int) -> int:
    """The biggest size (down to the smallest readable) at which all the lines
    fit."""
    size = max(MIN_TEXT, int(height / (len(lines) * (1 + SPACING) - SPACING)))
    while size > MIN_TEXT and not _fits(lines, weights, width, size):
        size -= 1
    return size


def _fits(lines: list[str], weights: list[bool], width: int, size: int) -> bool:
    return all(
        fonts.text_font(size, heavy).getlength(line) <= width
        for line, heavy in zip(lines, weights, strict=True)
    )
