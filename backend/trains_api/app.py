import traceback

from common.budget import BudgetExceeded
from common.loaders import load_train
from common.store import is_valid_train_no
from common.web import response


def handler(event, context):
    no = (event.get("pathParameters") or {}).get("number", "")
    if not is_valid_train_no(no):
        return response(400, {"error": "train number must be 5 digits"})
    try:
        items = load_train(no)
    except BudgetExceeded:
        return response(503, {"error": "This demo's monthly data allowance is used up. Trains already stored still work."})
    except Exception:
        print(traceback.format_exc())
        return response(502, {"error": "could not load this train right now"})
    if not items:
        return response(404, {"error": "train not found"})
    summary, stops = items[0], items[1:]
    return response(200, {
        "number": no,
        "name": summary.get("name"),
        "type": summary.get("type"),
        "runDays": summary.get("runDays"),
        "stops": [{"code": s["stationCode"], "name": s.get("stationName"),
                   "arrival": s.get("arrival"), "departure": s.get("departure")} for s in stops],
    })