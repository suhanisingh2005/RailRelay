import os
import time
from datetime import datetime, timezone

from botocore.exceptions import ClientError


class BudgetExceeded(Exception):
    pass


def spend_one(table, limit=None, now=None):
    limit = int(limit if limit is not None else os.environ.get("MONTHLY_REQUEST_LIMIT", "400"))
    now = now or datetime.now(timezone.utc)
    try:
        table.update_item(
            Key={"pk": "budget#" + now.strftime("%Y-%m")},
            UpdateExpression="ADD #u :one SET #t = :ttl",
            ConditionExpression="attribute_not_exists(#u) OR #u < :limit",
            ExpressionAttributeNames={"#u": "used", "#t": "ttl"},
            ExpressionAttributeValues={":one": 1, ":limit": limit,
                                       ":ttl": int(now.timestamp()) + 70 * 86400},
        )
    except ClientError as e:
        if e.response["Error"]["Code"] == "ConditionalCheckFailedException":
            raise BudgetExceeded("monthly API request budget reached") from e
        raise


def try_cooldown(table, key, seconds, now_ts=None):
    now_ts = int(now_ts if now_ts is not None else time.time())
    try:
        table.put_item(
            Item={"pk": key, "until": now_ts + seconds, "ttl": now_ts + seconds + 3600},
            ConditionExpression="attribute_not_exists(pk) OR #u <= :now",
            ExpressionAttributeNames={"#u": "until"},
            ExpressionAttributeValues={":now": now_ts},
        )
        return True
    except ClientError as e:
        if e.response["Error"]["Code"] == "ConditionalCheckFailedException":
            return False
        raise   