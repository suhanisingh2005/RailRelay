import json
import os
import traceback
import urllib.parse

import boto3

from common.budget import try_cooldown
from common.emails import mask, normalize, subscribe, subscription_status
from common.loaders import table
from common.web import response


def handler(event, context):
    route = event.get("routeKey", "")
    topic = os.environ["TOPIC_ARN"]
    sns = boto3.client("sns")
    try:
        if route == "POST /email/subscribe":
            try:
                email = normalize(json.loads(event.get("body") or "{}").get("email"))
            except (ValueError, AttributeError):
                email = None
            if not email:
                return response(400, {"error": "enter a valid email address"})
            if subscription_status(sns, topic, email) == "confirmed":
                return response(200, {"status": "confirmed"})
            if not try_cooldown(table("META_TABLE"), f"email#{email}", 60):
                return response(200, {"status": "wait"})
            subscribe(sns, topic, email)
            return response(200, {"status": "pending", "email": mask(email)})
        if route == "GET /email/status":
            raw = (event.get("queryStringParameters") or {}).get("email")
            email = normalize(urllib.parse.unquote(raw)) if raw else None
            if not email:
                return response(400, {"error": "enter a valid email address"})
            return response(200, {"status": subscription_status(sns, topic, email)})
    except Exception:
        print(traceback.format_exc())
        return response(500, {"error": "could not process this email right now"})
    return response(404, {"error": "not found"})