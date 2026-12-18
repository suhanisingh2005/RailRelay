IRCTC_URL = "https://www.irctc.co.in/"
VALID_CLASSES = {"1A", "2A", "3A", "3E", "CC", "EC", "EA", "FC", "SL", "2S", "VS", "CH", "SH", "VC", "EV"}
CLASS_ORDER = ["3A", "CC", "SL", "2A", "1A", "EC", "3E", "2S"]


def pick_class(train_classes, preferred):
    classes = list(train_classes or [])
    if preferred in classes:
        return preferred
    for c in CLASS_ORDER:
        if c in classes:
            return c
    return preferred


def summarize(raw, day):
    rows = []
    if isinstance(raw, dict) and raw.get("success"):
        rows = (raw.get("data") or {}).get("calendar") or []
    for row in rows:
        if row.get("date") != day:
            continue
        code = str(row.get("statusCode") or "").upper()
        text = str(row.get("status") or "").upper()
        if row.get("isAvailable") or code.startswith("AVAIL"):
            n = row.get("availableSeats")
            return {"kind": "available",
                    "label": f"AVAILABLE - {n} seats" if n is not None else (text or "AVAILABLE")}
        label = text or code or "NOT AVAILABLE"
        if "WAIT" in code or "WL" in text:
            return {"kind": "waitlist", "label": label}
        if "RAC" in code or text.startswith("RAC"):
            return {"kind": "rac", "label": label}
        return {"kind": "unavailable", "label": label}
    return {"kind": "unknown", "label": "CHECK ON IRCTC"}