import json
import sys
from pathlib import Path

sys.path.insert(0, ".")
from backend.common.logic import live_delay_at, expected_delay

path = sorted(Path("data/samples").glob("live_*.json"))[-1]
live = json.loads(path.read_text())
d = live["data"]
print("file:", path.name, "| status:", d["status"], "| current delay:", d["delayMinutes"])
for code in ("CNB", "PRYJ", "DDU", "DNR"):
    info = live_delay_at(live, code)
    print(code, info["station_state"], info["provenance"], info["station_delay"],
          "-> expected", expected_delay(info))


#[-1] is the last element of the list path
#purpose of this script is to print the live data of the last file in the data/samples directory

