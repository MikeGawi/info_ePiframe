from datetime import datetime

import pytest

from info_ePiframe.template import (
    DASH,
    Field,
    Kind,
    Names,
    Value,
    parse,
    render,
)

KINDS = {
    "time": Kind.MOMENT,
    "load": Kind.NUMBER,
    "day": Kind.WHOLE,
    "weekday": Kind.TEXT,
    "host": Kind.TEXT,
}
VALUES: dict[str, Value] = {
    "time": datetime(2026, 12, 30, 9, 5),
    "load": 0.456,
    "day": 7,
    "weekday": Names("wednesday", "wed"),
    "host": "frame",
}


def text(template: str, defaults: dict[str, str] | None = None) -> str:
    return render(parse(template, KINDS), VALUES, defaults or {})


def test_parse() -> None:
    assert parse("Now {time:%H:%M} {{x}}", KINDS) == [
        "Now ",
        Field("time", "%H:%M"),
        " ",
        "{",
        "x",
        "}",
    ]
    assert parse("", KINDS) == []
    assert parse("{ day }", KINDS) == [Field("day")]


@pytest.mark.parametrize(
    ("template", "problem"),
    [
        ("{nothing}", "no field {nothing}"),
        ("{x.__class__}", "no field"),
        ("{Time}", "no field"),
        ("a { b", "a lone {"),
        ("a } b", "a lone }"),
        ("{load:xyz}", "a wrong number format"),
        ("{day:.q}", "a wrong number format"),
        ("{time:HH}", "codes like %H:%M"),
        ("{weekday:loud}", "not one of short, upper, lower, capital: loud"),
    ],
)
def test_wrong(template: str, problem: str) -> None:
    with pytest.raises(ValueError, match=problem):
        parse(template, KINDS)


def test_formats() -> None:
    assert text("{time:%H:%M}") == "09:05"
    assert text("{load:.1f}") == "0.5"
    assert text("{day:02d}") == "07"
    assert text("{weekday:short}") == "wed"
    assert text("{weekday:short upper}") == "WED"
    assert text("{weekday:capital}") == "Wednesday"
    assert text("{host:upper}") == "FRAME"
    assert text("{host:lower}") == "frame"
    assert text("{host:short}") == "frame"  # no short form


def test_defaults() -> None:
    assert text("{time} {load} {weekday} {host}", {"time": "9:05", "load": "0.46"}) == (
        "9:05 0.46 wednesday frame"
    )
    assert text("{day}") == "7"


def test_unknown_value() -> None:
    assert render(parse("{load:.1f} {host}", KINDS), {}, {}) == f"{DASH} {DASH}"
