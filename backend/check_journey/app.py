import json
import traceback

from common.budget import BudgetExceeded
from common.journey import evaluate_journey, jsonable
from common.loaders import load_live, load_train
from common.validate import parse_plan
from common.web import response


def handler(event, context):
    try:
        travel_date, legs = parse_plan(json.loads(event.get("body") or "{}"))
    except ValueError as e:
        return response(400, {"error": str(e)})
    try:
        result = evaluate_journey(legs, travel_date, load_train, load_live)
    except BudgetExceeded:
        return response(503, {"error": "This demo's monthly data allowance is used up. Trains already stored still work."})
    except Exception:
        print(traceback.format_exc())
        return response(500, {"error": "could not evaluate this journey"})
    return response(200, jsonable(result))