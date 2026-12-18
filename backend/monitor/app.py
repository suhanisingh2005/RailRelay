import os
import traceback
from datetime import date, datetime, timedelta

import boto3
from boto3.dynamodb.conditions import Attr

from common.alerts import decide_alerts
from common.emails import confirmed_emails
from common.journey import evaluate_journey, jsonable
from common.loaders import IST, load_live, load_train, table
from common.store import to_dynamo

MAX_JOURNEYS_PER_RUN = 10
LEAD = timedelta(hours=6)
TAIL = timedelta(hours=1)


def no_live(train_no, origin_date):
    return None


def check_one(item, now, load_train_fn, load_live_fn, ignore_window=False, app_url=""):
    travel_date = date.fromisoformat(item["date"])
    plan = evaluate_journey(item["legs"], travel_date, load_train_fn, no_live)
    legs = plan["legs"]
    if not legs or not all(leg.get("ok") for leg in legs):
        return None
    if not ignore_window:
        start = legs[0]["scheduled_departure"] - LEAD
        end = legs[-1]["scheduled_arrival"] + TAIL
        if not start <= now <= end:
            return None
    result = evaluate_journey(item["legs"], travel_date, load_train_fn, load_live_fn)
    messages, new_state = decide_alerts(
        result, item.get("state"), now=now, app_url=app_url, journey_id=item.get("journeyId", ""))
    return result, messages, new_state


def scan_active(t):
    items = []
    kwargs = {"FilterExpression": Attr("active").eq(True)}
    while True:
        page = t.scan(**kwargs)
        items.extend(page["Items"])
        if "LastEvaluatedKey" not in page:
            return items
        kwargs["ExclusiveStartKey"] = page["LastEvaluatedKey"]


def split_unsubscribed(items, ok_emails):
    keep, drop = [], []
    for i in items:
        email = str(i.get("email", "")).lower()
        (drop if email and email not in ok_emails else keep).append(i)
    return keep, drop


def handler(event, context):
    ignore_window = bool(isinstance(event, dict) and event.get("ignore_window"))
    now = datetime.now(IST).replace(tzinfo=None)
    journeys = table("JOURNEY_TABLE")
    sns = boto3.client("sns")
    topic = os.environ["TOPIC_ARN"]
    app_url = os.environ.get("APP_URL", "")

    active = scan_active(journeys)
    removed = 0
    try:
        confirmed = confirmed_emails(sns, topic)
    except Exception:
        print(traceback.format_exc())
        confirmed = None  # could not read the subscription list, so remove nothing
    if confirmed is not None:
        active, dropped = split_unsubscribed(active, confirmed)
        for item in dropped:
            try:
                journeys.delete_item(Key={"journeyId": item["journeyId"]})
                removed += 1
            except Exception:
                print(traceback.format_exc())

    items = [i for i in active
             if i.get("email")
             and abs((date.fromisoformat(i["date"]) - now.date()).days) <= 2]
    checked = alerts = 0
    for item in items[:MAX_JOURNEYS_PER_RUN]:
        try:
            out = check_one(item, now, load_train, load_live, ignore_window, app_url)
            if out is None:
                continue
            result, messages, state = out
            for m in messages:
                sns.publish(
                    TopicArn=topic, Subject="RailRelay journey alert", Message=m,
                    MessageAttributes={"recipient": {
                        "DataType": "String", "StringValue": item["email"]}},
                )
            alerts += len(messages)
            journeys.update_item(
                Key={"journeyId": item["journeyId"]},
                UpdateExpression="SET #s = :s, lastResult = :r, lastChecked = :c",
                ExpressionAttributeNames={"#s": "state"},
                ExpressionAttributeValues={
                    ":s": to_dynamo(state),
                    ":r": to_dynamo(jsonable(result)),
                    ":c": now.isoformat(),
                },
            )
            checked += 1
        except Exception:
            print(traceback.format_exc())
    return {"checked": checked, "alerts": alerts, "removed": removed}