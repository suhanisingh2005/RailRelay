import json
import sys
from pathlib import Path

sys.path.insert(0, ".")
from backend.common.converter import convert_train

SAMPLES = Path("data/samples")
OUT = Path("data/schedules.json")

rows = []
trains = 0
for path in sorted(SAMPLES.glob("train_*.json")):
    raw = json.loads(path.read_text())
    if not raw.get("success"):
        print("skipping", path.name)
        continue
    rows.extend(convert_train(raw)) #rows is a list of dictionaries, as extend unpacks that returned list and adds each element one by one into list
    trains += 1

OUT.write_text(json.dumps(rows, indent=2))
print(f"wrote {len(rows)} items from {trains} train(s) to {OUT}")