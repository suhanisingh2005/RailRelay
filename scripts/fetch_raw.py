import json
import sys
from datetime import datetime
from pathlib import Path

from test_railradar import get

OUT = Path("data/samples")


def main():
    kind = sys.argv[1]
    if kind == "between":
        a, b = sys.argv[2], sys.argv[3]
        path = f"/v1/trains/between/{a}/{b}"
        name = f"between_{a}_{b}.json"
    elif kind == "train":
        n = sys.argv[2]
        path = f"/v1/trains/{n}?haltsOnly=true"
        name = f"train_{n}.json"
    elif kind == "live":
        n = sys.argv[2]
        path = f"/v1/trains/{n}/live?haltsOnly=true"
        name = f"live_{n}_{datetime.now():%Y%m%d_%H%M}.json"
    else:
        sys.exit("usage: fetch_raw.py between A B | train NUMBER | live NUMBER")
    data = get(path)
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / name).write_text(json.dumps(data, indent=2))
    print("saved", OUT / name)


if __name__ == "__main__":
    main()


    #sys.argv is a list of command line arguments, argument vector
    #cl commands are like python scripts/fetch_raw.py between NDLS CNB
    #python scripts/fetch_raw.py train 12424
    #python scripts/fetch_raw.py live 12424
    #sys.agrv[0] is the scripts/fetch_raw.py file
    #sys.agrv[1] is the between or train or live
    #sys.agrv[2] is the NDLS
    #sys.agrv[3] is the CNB
    #f"astring{variable}" is an f-string here we can insert variable values
    #?haltsOnly=true is a query(can be put after the path),it asks the API to return only stations where the train actually stops.

