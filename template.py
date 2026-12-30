"""The template of an info tile: text with fields, e.g.
``{weekday:capital}, {date}\\n{time:%H:%M}``.

Parsed here, not with ``str.format`` (that one would read attributes of the
values, ``{x.__class__}``). ``{{`` and ``}}`` are the braces themselves. A field
is ``{name}`` or ``{name:format}``; the format depends on the kind of the field:

- a moment (``time``, ``date``, ``photo_taken``): ``strftime`` codes, e.g.
  ``%H:%M`` or ``%d.%m.%Y`` (``%A`` and ``%B`` are English: ``{weekday}`` and
  ``{month}`` have the names in the language of the tiles);
- a number (``load5``, ``cpu_temp``...): a number format, e.g. ``.1f``, ``.0%``;
  a whole number (``day``, ``week``...) also ``02d``;
- a text (``weekday``, ``hostname``...): words of ``short`` (the short name of a
  day or a month), ``upper``, ``lower``, ``capital`` (the first letter), e.g.
  ``{weekday:short capital}``.

A value that is unknown (no photo, no CPU temperature) is a dash.
"""

import re
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from datetime import datetime
from enum import Enum

DASH = "\u2013"
_TOKEN = re.compile(r"\{\{|\}\}|\{([^{}]*)\}|[{}]")
_NAME = re.compile(r"[a-z][a-z0-9_]*")
WORDS = ("short", "upper", "lower", "capital")


class Kind(Enum):
    MOMENT = "moment"
    NUMBER = "number"
    WHOLE = "whole"  # a whole number: also the formats of integers (03d)
    TEXT = "text"


@dataclass(frozen=True)
class Names:
    """A name with its short form: a day, a month."""

    full: str
    short: str


Value = datetime | float | str | Names | None


@dataclass(frozen=True)
class Field:
    name: str
    spec: str = ""


Piece = str | Field


def parse(template: str, kinds: Mapping[str, Kind]) -> list[Piece]:
    """The texts and the fields of ``template``; raise ``ValueError`` saying
    what is wrong (an unknown field, a wrong format, a lone brace)."""
    pieces: list[Piece] = []
    done = 0
    for match in _TOKEN.finditer(template):
        pieces.append(template[done : match.start()])
        pieces.append(_piece(match, kinds))
        done = match.end()
    pieces.append(template[done:])
    return [piece for piece in pieces if piece != ""]


def _piece(match: re.Match[str], kinds: Mapping[str, Kind]) -> Piece:
    token = match[0]
    if token in ("{{", "}}"):
        return token[0]
    if match[1] is None:
        raise ValueError(f"a lone {token}: write {token}{token} for the brace itself")
    name, _, spec = match[1].partition(":")
    name = name.strip()
    if not (_NAME.fullmatch(name) and name in kinds):
        raise ValueError(f"no field {{{name}}}")
    field = Field(name, spec)
    check_spec(field, kinds[name])
    return field


def check_spec(field: Field, kind: Kind) -> None:
    """Raise ``ValueError`` when the format of ``field`` doesn't fit its kind."""
    if not field.spec:
        return
    check = {Kind.TEXT: _check_words, Kind.MOMENT: _check_moment}.get(
        kind, _check_number
    )
    problem = check(field.spec, kind)
    if problem:
        raise ValueError(f"{{{field.name}}}: {problem}")


def _check_words(spec: str, _: Kind) -> str:
    wrong = [word for word in spec.split() if word not in WORDS]
    return f"not one of {', '.join(WORDS)}: {wrong[0]}" if wrong else ""


def _check_number(spec: str, kind: Kind) -> str:
    try:
        format(15 if kind is Kind.WHOLE else 1.5, spec)
    except ValueError:
        return f"a wrong number format {spec}"
    return ""


def _check_moment(spec: str, _: Kind) -> str:
    return "" if "%" in spec else "a time format needs codes like %H:%M"


def render(
    pieces: Sequence[Piece],
    values: Mapping[str, Value],
    defaults: Mapping[str, str],
) -> str:
    """The text of the ``pieces`` with ``values`` (``defaults``: the text of a
    field without a format, already made)."""
    return "".join(
        piece if isinstance(piece, str) else _text(piece, values, defaults)
        for piece in pieces
    )


def _text(
    field: Field, values: Mapping[str, Value], defaults: Mapping[str, str]
) -> str:
    value = values.get(field.name)
    if value is None:
        return DASH
    if not field.spec:
        return _plain(field.name, value, defaults)
    if isinstance(value, datetime):
        return value.strftime(field.spec)
    if isinstance(value, float | int):
        return format(value, field.spec)
    return _words(value, field.spec.split())


def _words(value: str | Names, words: list[str]) -> str:
    if isinstance(value, Names):
        text = value.short if "short" in words else value.full
    else:
        text = value
    if "upper" in words:
        return text.upper()
    if "lower" in words:
        return text.lower()
    if "capital" in words:
        return text[:1].upper() + text[1:]
    return text


def _plain(name: str, value: Value, defaults: Mapping[str, str]) -> str:
    """The text of a field without a format: its default, else as it is."""
    found = defaults.get(name)
    if found is not None:
        return found
    return value.full if isinstance(value, Names) else str(value)
