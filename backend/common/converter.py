from datetime import datetime, timezone


def convert_train(raw):
    data = raw["data"]
    train = data["train"]
    no = train["number"]
    items = [{
        "trainNo": no,
        "seq": 0,
        "name": train["name"],
        "type": train["type"],
        "runDays": train["runDays"],
        "source": train["source"]["code"],
        "destination": train["destination"]["code"],
        "classes": list(train.get("classes") or train.get("availableClasses") or []),
        "fetchedAt": datetime.now(timezone.utc).isoformat(),
    }]
    for stop in data["route"]:
        if not stop.get("isHalt", True):
            continue
        item = {
            "trainNo": no,
            "seq": stop["sequence"],
            "stationCode": stop["station"]["code"],
            "stationName": stop["station"]["name"],
        }
        if "arrival" in stop:
            item["arrival"] = stop["arrival"]
            item["arrivalDayOffset"] = stop["arrivalDay"] - 1
        if "departure" in stop:
            item["departure"] = stop["departure"]
            item["departureDayOffset"] = stop["departureDay"] - 1
        if "platform" in stop:
            item["platform"] = stop["platform"]
        item["distanceKm"] = stop["distance"]
        items.append(item)
    return items