"""Чистые функции проверки ввода (без aiogram) — их легко тестировать."""
import math
import re

MAX_TEXT_LEN = 4000
_NUMBER_RE = re.compile(r"[+-]?\d+(\.\d+)?", re.ASCII)


def parse_number(raw: str) -> float | None:
    """'42', '-3,5', '1 000' -> число. Буквы, '1e5', 'nan', 'inf' -> None."""
    s = raw.strip().replace(",", ".").replace(" ", "")
    if not _NUMBER_RE.fullmatch(s):
        return None
    value = float(s)
    return value if math.isfinite(value) else None


def parse_text(raw: str) -> str | None:
    s = raw.strip()
    return s if 0 < len(s) <= MAX_TEXT_LEN else None


def toggle(selected: list[int], option_id: int) -> list[int]:
    """Добавляет вариант в выбор или убирает, если он уже выбран."""
    if option_id in selected:
        return [i for i in selected if i != option_id]
    return [*selected, option_id]
