from datetime import date

import pytest

from backend.common.journeys import make_item
from backend.common.validate import parse_plan


def test_parse_plan_cleans_input():
    d, legs = parse_plan({"date": "2026-12-14",
                          "legs": [{"train": 12034, "from": "ndls", "to": "cnb"}]})
    assert d == date(2026, 12, 14)
    assert legs == [{"train": "12034", "from": "NDLS", "to": "CNB"}]


def test_parse_plan_rejects_junk():
    bad_inputs = [None, [], {}, {"date": "x", "legs": []},
                  {"date": "2026-12-14", "legs": [{"train": "1", "from": "A", "to": "B"}]}]
    for bad in bad_inputs:
        with pytest.raises(ValueError):
            parse_plan(bad)


def test_make_item_defaults():
    item = make_item(date(2026, 12, 14), [{"train": "12034", "from": "NDLS", "to": "CNB"}])
    assert len(item["journeyId"]) == 12 and item["active"] is True and item["ttl"] > 0


def test_parse_plan_keeps_valid_travel_time():
    _, legs = parse_plan({"date": "2026-12-14", "legs": [
        {"train": "12034", "from": "ndls", "to": "cnb"},
        {"train": "12424", "from": "nzm", "to": "pryj", "transfer": "45"}]})
    assert legs[1]["transfer"] == 45 and "transfer" not in legs[0]


def test_parse_plan_rejects_bad_travel_time():
    for bad in ("abc", 0, 361, -5):
        with pytest.raises(ValueError):
            parse_plan({"date": "2026-12-14", "legs": [
                {"train": "12034", "from": "NDLS", "to": "CNB", "transfer": bad}]})    