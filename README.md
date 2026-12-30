<img src="https://github.com/MikeGawi/info_ePiframe/blob/master/assets/info.png" width="800">

# Info_ePiframe

<img src="https://raw.githubusercontent.com/MikeGawi/info_ePiframe/badges/tests.svg" alt="tests"> <img src="https://raw.githubusercontent.com/MikeGawi/info_ePiframe/badges/coverage.svg" alt="coverage"> <img src="https://raw.githubusercontent.com/MikeGawi/info_ePiframe/badges/ruff.svg" alt="ruff"> <img src="https://raw.githubusercontent.com/MikeGawi/info_ePiframe/badges/mypy.svg" alt="mypy"> <img src="https://raw.githubusercontent.com/MikeGawi/info_ePiframe/badges/epiframe.svg" alt="ePiframe">

Shows texts made from a template of fields in tiles on [ePiframe](https://github.com/MikeGawi/ePiframe): the day and
the time, the state of the frame (load, CPU temperature, memory, disk, uptime, address) or the photo on the frame
(its name, when it was taken). No external service.

This plugin has been created with the [ePiframe_plugin](https://github.com/MikeGawi/ePiframe_plugin) template.

## Requirements

* [ePiframe](https://github.com/MikeGawi/ePiframe) 2.7 or newer (kinds of tile with their own settings). An older
  ePiframe doesn't load the plugin and says so in the log and on the *Plugins* page.
* Nothing else to install.

## How it works

* The *Text* tile is placed on the *Tiles* page of the WebUI (*Plugins → Tiles*) in any size: *small*, *wide*,
  *large*, a *strip* along an edge or *cells* (any rectangle of cells). It can be placed many times, each with its
  own settings:
  * *Template*: the text with fields, several lines (default: `{weekday:capital}, {date}` and `{time}`);
  * *Align*: left, center or right;
  * *Bold*: the first line, all or none.
* The lines are drawn as big as they all fit (one size), in the middle of the tile; a line too long even at the
  smallest readable size ends with "…".
* The look follows the tile theme of ePiframe (light, dark, clear on the photo) in the colors of the display; the
  names of days and months follow `[General] language` of ePiframe (en, pl, de, fr, es, it, nl, pt, cs).
* The tiles are drawn at every photo change. With `refresh_minutes` the templates are filled again so often and a
  changed text (a clock, the load) is put on the photo without a new photo, within the working hours, not more often
  than `overlay_interval` of ePiframe. **On e-Paper every change is a refresh of the panel**: a clock that changes
  every minute wears the panel and flashes; there, choose 15 minutes or more, or no refresh (0: only at the photo
  change, the default).

## The template

A field is `{name}` or `{name:format}`; `{{` and `}}` are the braces themselves. A wrong field or format is shown on
the *Tiles* page when the tile is saved. A value that can't be read (no photo, no CPU temperature) is a dash.

| Field | Kind | Without a format |
|-------|------|------------------|
| `time` | moment | `9:05` |
| `date` | moment | `30 December` (in the language) |
| `weekday` | text | `Wednesday` (`short`: `Wed`) |
| `day`, `month_number`, `year` | whole number | `30`, `12`, `2026` |
| `month` | text | `December` (`short`: `Dec`) |
| `week` | whole number | the ISO week, `53` |
| `day_of_year` | whole number | `364` |
| `hostname`, `ip` | text | the name and the address of the frame in its network |
| `version` | text | the version of ePiframe, `v2.7.0` |
| `uptime` | text | `2 d 3 h`, `3 h 5 min` |
| `uptime_days` | whole number | `2` |
| `load1`, `load5`, `load15` | number | the load of 1, 5, 15 minutes, `0.46` |
| `cpu_temp` | number | the CPU temperature in °C, `48` |
| `memory` | number | the memory in use, %, `45` |
| `disk` | number | the disk in use, %, `37` |
| `disk_free` | number | the free disk, GB, `7.4` |
| `photo_taken` | moment | `14 July 2024` |
| `photo_name` | text | the file name of the photo |
| `photo_source` | text | `Local`, `Drive` or the source of a plugin (`plugin:` and its folder, e.g. `plugin:immich_ePiframe`) |
| `photo_size` | text | `4032×3024` |

The formats:

* a **moment**: the codes of [`strftime`](https://docs.python.org/3/library/datetime.html#format-codes), e.g.
  `{time:%H:%M:%S}`, `{date:%d.%m.%Y}`, `{photo_taken:%Y}` (`%A` and `%B` are English: use `{weekday}` and `{month}`
  for the names in the language);
* a **number**: a [number format](https://docs.python.org/3/library/string.html#format-specification-mini-language),
  e.g. `{load5:.1f}`, `{cpu_temp:.1f}`; a **whole number** also `{day:02d}`;
* a **text**: the words `short` (the short name of a day or a month), `upper`, `lower`, `capital` (the first letter),
  e.g. `{weekday:short upper}`.

Examples:

```
{weekday:capital}, {date}
{time:%H:%M}
```

```
load {load1} {load5} {load15}
CPU {cpu_temp}°C  RAM {memory}%
up {uptime}  {version}
```

```
{photo_name}
{photo_taken} · {photo_size}
```

## Installation

On ePiframe 2.7 or newer: *Plugins - Install* in the WebUI, then restart the service (*Tools - Restart Service*).

By hand, on working ePiframe:

* Clone to ePiframe plugins path:
	```
	cd <ePiframe path>/plugins
	git clone https://github.com/MikeGawi/info_ePiframe info_ePiframe
	```

OR

* Download and extract:
	```
	cd <ePiframe path>/plugins
	wget -q https://github.com/MikeGawi/info_ePiframe/archive/master.zip -O info_ePiframe.zip
	unzip info_ePiframe.zip
	mv info_ePiframe-master info_ePiframe
	rm info_ePiframe.zip
	```

With the ePiframe DEB package the plugins folder is */var/lib/epiframe/plugins* (owned by the `epiframe` user:
`cd /var/lib/epiframe/plugins` and `sudo -u epiframe git clone ...`).

The plugin folder name must stay a valid Python name (letters, digits, `_`), e.g. `info_ePiframe`: ePiframe
skips plugins in folders with dashes or dots.

## Configuration

* Configure with the file [*config.cfg*](https://github.com/MikeGawi/info_ePiframe/blob/master/config.cfg) inside
  *ePiframe_path/plugins/info_ePiframe*

OR

* In ePiframe WebUI (if enabled) under *Plugins - Info*

| Entry | Default | |
|-------|---------|---|
| `is_enabled` | `0` | Turn the plugin on |
| `refresh_minutes` | `0` | Fill the templates again every this many minutes; 0: only at the photo change |

The templates are settings of the tiles, on the *Tiles* page. Check the configuration with `epiframe check-config`,
restart the ePiframe service (*Tools - Restart Service* in the WebUI or `sudo systemctl restart ePiframe`) and place
the tiles on the *Tiles* page.

## Development

The tests run in the ePiframe environment (a checkout of ePiframe 2.7 or newer, set up with `uv sync`; the test
fixtures are in `epiframe.plugins.testing`):

```
cd <ePiframe checkout>/plugins
git clone https://github.com/MikeGawi/info_ePiframe info_ePiframe
cd info_ePiframe
uv run --project ../.. ruff check . && uv run --project ../.. ruff format --check .
uv run --project ../.. pytest --cov
(cd .. && uv run --project .. mypy --config-file info_ePiframe/pyproject.toml -p info_ePiframe)
```

The [workflow](.github/workflows/plugin.yml) runs the same on every push and pull request (the shared workflow of
[ePiframe_plugin](https://github.com/MikeGawi/ePiframe_plugin/blob/master/docs/SETUP.md#ci-and-badges)) and keeps
the badges up to date.

## License

[LGPL-2.1](LICENSE). The fonts and the drawing come from ePiframe.
