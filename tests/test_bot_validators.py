import pytest

from bot.validators import parse_number, parse_text, toggle


@pytest.mark.parametrize(
    "raw, expected",
    [("42", 42.0), ("-3,5", -3.5), (" 7.25 ", 7.25), ("1 000", 1000.0), ("+5", 5.0)],
)
def test_parse_number_accepts_numbers(raw, expected):
    assert parse_number(raw) == expected


@pytest.mark.parametrize("raw", ["abc", "12abc", "", "1e5", "nan", "inf", "--1", "1.2.3", "٣"])
def test_parse_number_rejects_garbage(raw):
    assert parse_number(raw) is None


def test_parse_text():
    assert parse_text("  hello ") == "hello"
    assert parse_text("   ") is None
    assert parse_text("x" * 4001) is None


def test_toggle_adds_and_removes():
    assert toggle([], 1) == [1]
    assert toggle([1, 2], 2) == [1]
    assert toggle([1], 3) == [1, 3]
