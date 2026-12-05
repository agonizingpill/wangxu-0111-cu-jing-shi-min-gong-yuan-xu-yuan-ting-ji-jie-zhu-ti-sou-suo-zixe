"""Seasonal catalogue vocabulary shared by site and editing commands."""
from enum import StrEnum
import re
import unicodedata

from runtime.errors import BusinessError

STAMP = re.compile(r"[A-Z0-9][A-Z0-9-]{1,37}\Z")
SEASONS = {"spring", "summer", "autumn", "winter"}
TOPICS = {"wish", "garden", "quiet", "photo", "shelter", "festival"}


class Access(StrEnum):
    open = "open"
    view = "view_only"
    closed = "closed"


def shape(body, keys, allowed=()):
    actual = set(body)
    require = set(keys)
    if require-actual or actual-require-set(allowed):
        raise BusinessError("Unexpected fields for seasonal pavilion record", 422, code="fields")


def key(raw, label):
    if not isinstance(raw, str) or not STAMP.fullmatch(raw):
        raise BusinessError(f"{label} needs a known park or archive code", 422)
    return raw


def word(raw, label, *, minimum=1, maximum=160):
    if not isinstance(raw, str):
        raise BusinessError(f"{label} must be text", 422)
    result = raw.strip()
    if not minimum <= len(result) <= maximum or any(
        unicodedata.category(char) in {"Cc", "Cs"} for char in result
    ):
        raise BusinessError(f"{label} has unsupported text", 422)
    return result


def select(raw, label, expected):
    if not isinstance(raw, str) or raw not in expected:
        raise BusinessError(f"{label} outside catalogue vocabulary", 422)
    return raw


def integer(raw, label, low, high):
    if type(raw) is not int or not low <= raw <= high:
        raise BusinessError(f"{label} must be an integer from {low} through {high}", 422)
    return raw


def normalized(phrase):
    cleaned = unicodedata.normalize("NFKC", phrase).casefold()
    fragments = []
    for char in cleaned:
        category = unicodedata.category(char)
        if category.startswith(("L", "N")):
            fragments.append(char)
        elif fragments and fragments[-1] != " ":
            fragments.append(" ")
    return "".join(fragments).strip()
