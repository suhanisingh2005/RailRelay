import hashlib
import hmac
import secrets

CODE_TTL = 600
MAX_TRIES = 5


def new_code():
    return f"{secrets.randbelow(1_000_000):06d}"


def _digest(email, code):
    return hashlib.sha256(f"{email}|{code}".encode()).hexdigest()


def store_code(meta, email, code, now):
    meta.put_item(Item={"pk": f"code#{email}", "digest": _digest(email, code),
                        "until": now + CODE_TTL, "tries": 0, "ttl": now + CODE_TTL + 3600})


def check_code(meta, email, code, now):
    row = meta.get_item(Key={"pk": f"code#{email}"}).get("Item")
    if not row or int(row["until"]) < now or int(row.get("tries", 0)) >= MAX_TRIES:
        return False
    if not hmac.compare_digest(row["digest"], _digest(email, str(code).strip())):
        meta.update_item(Key={"pk": f"code#{email}"}, UpdateExpression="ADD tries :one",
                         ExpressionAttributeValues={":one": 1})
        return False
    meta.delete_item(Key={"pk": f"code#{email}"})
    return True