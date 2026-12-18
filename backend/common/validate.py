from datetime import date

from .store import is_valid_train_no


def parse_plan(body):
    try:
        travel_date = date.fromisoformat(body["date"])
        legs = body["legs"]
    except (KeyError, TypeError, ValueError):
        raise ValueError('send JSON like {"date": "2026-12-14", "legs": [{"train": "12034", "from": "NDLS", "to": "CNB"}]}')
    if not isinstance(legs, list) or not 1 <= len(legs) <= 4:
        raise ValueError("legs must be a list of 1 to 4 items")
    clean = []
    for leg in legs:
        if (not isinstance(leg, dict)
                or not is_valid_train_no(str(leg.get("train", "")))
                or not leg.get("from") or not leg.get("to")):
            raise ValueError("each leg needs a 5-digit train, from and to")
        item = {
            "train": str(leg["train"]),
            "from": str(leg["from"]).upper(),
            "to": str(leg["to"]).upper(),
        }
        if leg.get("transfer") not in (None, ""):
            try:
                minutes = int(leg["transfer"])
            except (TypeError, ValueError):
                raise ValueError("travel time between stations must be a whole number of minutes")
            if not 1 <= minutes <= 360:
                raise ValueError("travel time between stations must be between 1 and 360 minutes")
            item["transfer"] = minutes
        clean.append(item)
    return travel_date, clean

    #leg is each train journey of one big journey