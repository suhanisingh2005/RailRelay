import json
from pathlib import Path

from backend.common.converter import convert_train
from backend.common.store import get_train, is_valid_train_no

ITEM = [{"trainNo": "1", "seq": 0}]


def test_valid_train_numbers():
    assert is_valid_train_no("22436")
    assert not is_valid_train_no("2243")
    assert not is_valid_train_no("2243a")
    assert not is_valid_train_no(22436)


def test_cache_hit_makes_no_api_call():
    calls = []
    out = get_train("1", load=lambda n: ITEM, save=calls.append,
                    fetch_raw=lambda n: calls.append("fetch"), convert=lambda r: r)
    assert out == ITEM and calls == []


def test_miss_fetches_converts_and_saves():
    saved = []
    out = get_train("1", load=lambda n: [], save=saved.append,
                    fetch_raw=lambda n: {"x": 1}, convert=lambda r: ITEM)
    assert out == ITEM and saved == [ITEM]


def test_unknown_train_returns_none_and_saves_nothing():
    saved = []
    out = get_train("9", load=lambda n: [], save=saved.append,
                    fetch_raw=lambda n: None, convert=lambda r: r)
    assert out is None and saved == []


def test_converter_on_real_sample():
    raw = json.loads(Path("data/samples/train_22436.json").read_text())
    items = convert_train(raw)
    assert items[0]["seq"] == 0 and items[0]["trainNo"] == "22436"
    cnb = [i for i in items if i.get("stationCode") == "CNB"][0]
    assert cnb["arrival"] == "10:08" and cnb["arrivalDayOffset"] == 0
    assert "arrival" not in items[1]  # first stop has no arrival
    assert items[0]["classes"] == ["CC"]


def test_floats_become_decimals_for_dynamodb():
    from decimal import Decimal
    from backend.common.store import to_dynamo
    assert to_dynamo({"d": 440.4})["d"] == Decimal("440.4")

    
