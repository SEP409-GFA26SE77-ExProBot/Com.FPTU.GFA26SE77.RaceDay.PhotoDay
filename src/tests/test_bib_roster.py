from __future__ import annotations

import pytest

from app.services.bib_roster import (
    format_webapi_bib,
    normalize_alnum,
    parse_webapi_bib,
    resolve_against_roster,
)


def test_normalize_alnum_strips_punctuation_and_uppercases():
    assert normalize_alnum(" a-0020 ") == "A0020"
    assert normalize_alnum("21_0099f") == "210099F"
    assert normalize_alnum("") == ""


def test_format_and_parse_webapi_bib():
    assert format_webapi_bib("a", 20) == "A0020"
    assert format_webapi_bib("21", 20) == "210020"
    assert format_webapi_bib("", 7) == "0007"
    assert parse_webapi_bib("A0020") == ("A", 20)
    assert parse_webapi_bib("210020") == ("21", 20)
    assert parse_webapi_bib("20") == ("", 20)
    with pytest.raises(ValueError):
        format_webapi_bib("A", 0)
    with pytest.raises(ValueError):
        format_webapi_bib("A", 10000)


def test_resolve_against_roster_unambiguous_variants():
    hm_roster = {f"A{n:04d}" for n in range(20, 50)}
    assert resolve_against_roster("0020", hm_roster) == "A0020"
    assert resolve_against_roster("20", hm_roster) == "A0020"
    assert resolve_against_roster("A20", hm_roster) == "A0020"
    assert resolve_against_roster("a-0020", hm_roster) == "A0020"
    assert resolve_against_roster("0099", hm_roster) is None


def test_resolve_against_roster_ambiguous_sequence_returns_none():
    ambiguous = {"A0020", "210020"}
    assert resolve_against_roster("0020", ambiguous) is None
    assert resolve_against_roster("20", ambiguous) is None
    assert resolve_against_roster("A0020", ambiguous) == "A0020"
    assert resolve_against_roster("210020", ambiguous) == "210020"


def test_resolve_against_roster_empty_roster_normalizes():
    assert resolve_against_roster(" a-80183 ", set()) == "A80183"
    assert resolve_against_roster("", {"A0020"}) is None
