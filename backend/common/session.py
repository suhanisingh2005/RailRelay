import hashlib
import secrets

SESSION_TTL = 2 * 3600


def _hash(token):
    return hashlib.sha256(str(token).encode()).hexdigest()


def new_session(meta, email, now):
    token = secrets.token_urlsafe(24)
    meta.put_item(Item={"pk": f"session#{_hash(token)}", "email": email,
                        "until": now + SESSION_TTL, "ttl": now + SESSION_TTL + 3600})
    return token


def check_session(meta, email, token, now):
    if not token or not isinstance(token, str) or len(token) > 100:
        return False
    row = meta.get_item(Key={"pk": f"session#{_hash(token)}"}).get("Item")
    return bool(row and row.get("email") == email and int(row["until"]) >= now)