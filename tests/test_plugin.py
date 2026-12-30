import json
import logging
import shutil
from datetime import datetime, timedelta
from pathlib import Path
from unittest.mock import MagicMock

import pytest
from PIL import ImageChops

from epiframe.config.property import ConfigError
from epiframe.photos.model import Details, Photo
from epiframe.plugins.base import PluginContext
from epiframe.plugins.schedule import Schedule
from epiframe.plugins.testing import MakePlugin, MakeTile, check_plugin
from epiframe.tiles.model import Tile, TileSize
from info_ePiframe import _plugin
from info_ePiframe._plugin import (
    DEFAULT,
    KEPT,
    KIND,
    SHOWN_FILE,
    Plugin,
    check_template,
    draw_text,
    fill,
)

ROOT = Path(__file__).resolve().parent.parent
NOW = datetime(2026, 12, 30, 9, 5).astimezone()
PHOTO = Photo("/photos/Tatry.jpg", "Local", NOW, Details(taken=datetime(2024, 7, 14)))


class GlobalConfig:
    def get(self, name: str) -> str:
        return {"language": "en"}[name]

    def getint(self, name: str) -> int:
        return int(self.get(name))


@pytest.fixture
def folder(tmp_path: Path) -> Path:
    folder = tmp_path / "info_ePiframe"
    shutil.copytree(ROOT / "default", folder / "default")
    config = (ROOT / "default" / "config.default").read_text()
    (folder / "config.cfg").write_text(config.replace("is_enabled=0", "is_enabled=1"))
    return folder


@pytest.fixture
def now(monkeypatch: pytest.MonkeyPatch) -> list[datetime]:
    moment = [NOW]
    monkeypatch.setattr(_plugin, "_now", lambda: moment[0])
    return moment


@pytest.fixture
def plugin(folder: Path, now: list[datetime]) -> Plugin:
    context = PluginContext(folder, logging.getLogger("test.info"), GlobalConfig())
    return Plugin(context)


def every(folder: Path, minutes: int) -> None:
    config = folder / "config.cfg"
    config.write_text(
        config.read_text().replace("refresh_minutes=0", f"refresh_minutes={minutes}")
    )


def tile(make_tile: MakeTile, template: str = DEFAULT, **more: str) -> Tile:
    settings = {"template": template, "align": "center", "bold": "first", **more}
    made = make_tile(TileSize.WIDE, kind="text", settings=settings)
    made.photo = PHOTO
    return made


def differs(first: Tile, second: Tile) -> bool:
    return ImageChops.difference(first.image, second.image).getbbox() is not None


def test_plugin_checks(make_plugin: MakePlugin, make_tile: MakeTile) -> None:
    """The checks of ePiframe for every plugin: every size and theme."""
    check_plugin(make_plugin(), make_tile)


def test_metadata(plugin: Plugin) -> None:
    assert plugin.requires == "2.7"
    assert plugin.tile_kinds() == [KIND]
    assert all(
        plugin.implements(hook)
        for hook in ("schedule", "refresh", "tile_kinds", "draw_tile")
    )
    assert TileSize.CELLS in KIND.sizes


def test_config_file_is_the_default() -> None:
    assert (ROOT / "config.cfg").read_text() == (
        ROOT / "default/config.default"
    ).read_text()


def test_settings(plugin: Plugin, folder: Path) -> None:
    assert plugin.config.check() == []
    every(folder, -1)
    with pytest.raises(ConfigError):
        Plugin(plugin.context).config.check()


def test_schedule(plugin: Plugin, folder: Path) -> None:
    assert plugin.schedule() is None  # only at the photo change
    every(folder, 15)
    assert Plugin(plugin.context).schedule() == Schedule(every=timedelta(minutes=15))


def test_check_template() -> None:
    check_template(DEFAULT)
    with pytest.raises(ValueError, match="no field"):
        check_template("{nothing}")
    assert KIND.options[0].problem("{time:%H}") == ""
    assert "lone" in KIND.options[0].problem("{")


def test_fill(tmp_path: Path) -> None:
    assert fill(DEFAULT, NOW, "en", {}, tmp_path) == "Wednesday, 30 December\n9:05"
    assert fill("{photo_name}", NOW, "en", {}, tmp_path) == "\u2013"


def test_draw_tile(plugin: Plugin, make_tile: MakeTile, folder: Path) -> None:
    drawn = tile(make_tile, "{photo_name}\n{photo_taken}")
    plugin.draw_tile(drawn)

    shown = json.loads((folder / SHOWN_FILE).read_text())
    assert shown["texts"] == {
        "en\n{photo_name}\n{photo_taken}": "Tatry.jpg\n14 July 2024"
    }
    assert shown["photo"]["photo_taken"].startswith("2024-07-14")
    assert differs(drawn, make_tile(TileSize.WIDE))


def test_refresh(plugin: Plugin, make_tile: MakeTile, now: list[datetime]) -> None:
    assert plugin.refresh(MagicMock()) is False  # nothing drawn yet
    plugin.draw_tile(tile(make_tile, "{time} {photo_taken:%Y}"))
    assert plugin.refresh(MagicMock()) is False  # the same minute
    now[0] = NOW + timedelta(minutes=1)
    assert plugin.refresh(MagicMock()) is True


def test_kept_texts(plugin: Plugin, make_tile: MakeTile, folder: Path) -> None:
    for number in range(KEPT + 3):
        plugin.draw_tile(tile(make_tile, f"{number} {{day}}"))
    plugin.draw_tile(tile(make_tile, "5 {day}"))  # again: the newest
    texts = json.loads((folder / SHOWN_FILE).read_text())["texts"]
    assert len(texts) == KEPT
    assert next(iter(texts)) == "en\n5 {day}"


@pytest.mark.parametrize("content", ["not json", "[1, 2]"])
def test_damaged_shown(plugin: Plugin, folder: Path, content: str) -> None:
    (folder / SHOWN_FILE).write_text(content)
    assert plugin.refresh(MagicMock()) is False


@pytest.mark.parametrize("align", ["left", "center", "right"])
@pytest.mark.parametrize("bold", ["first", "all", "none"])
def test_draw_text(make_tile: MakeTile, align: str, bold: str) -> None:
    drawn = make_tile(TileSize.WIDE)
    draw_text(drawn, "Wednesday\n9:05", align, bold)
    assert differs(drawn, make_tile(TileSize.WIDE))


def test_long_text_is_shortened(make_tile: MakeTile) -> None:
    drawn = make_tile(TileSize.SMALL)
    draw_text(drawn, "a very long line of text " * 10, "left", "none")
    assert differs(drawn, make_tile(TileSize.SMALL))
