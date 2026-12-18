import json
import re

EMAIL_RE = re.compile(r"^[^@\s]{1,64}@[^@\s]{1,255}\.[^@\s]{2,}$")


def normalize(email):
    email = str(email or "").strip().lower()
    return email if len(email) <= 254 and EMAIL_RE.match(email) else None


def mask(email):
    name, _, domain = email.partition("@")
    return f"{name[:1]}***@{domain}"


def subscription_status(sns, topic_arn, email):
    token, found = None, "none"
    while True:
        kwargs = {"TopicArn": topic_arn}
        if token:
            kwargs["NextToken"] = token
        page = sns.list_subscriptions_by_topic(**kwargs)
        for sub in page.get("Subscriptions", []):
            if sub.get("Endpoint", "").lower() != email:
                continue
            if str(sub.get("SubscriptionArn", "")).startswith("arn:"):
                return "confirmed"
            found = "pending"
        token = page.get("NextToken")
        if not token:
            return found


def subscribe(sns, topic_arn, email):
    sns.subscribe(
        TopicArn=topic_arn,
        Protocol="email",
        Endpoint=email,
        Attributes={"FilterPolicy": json.dumps({"recipient": [email]})},
    )

def confirmed_emails(sns, topic_arn):
    """Every confirmed email address on the topic, lowercase."""
    found, token = set(), None
    while True:
        kwargs = {"TopicArn": topic_arn}
        if token:
            kwargs["NextToken"] = token
        page = sns.list_subscriptions_by_topic(**kwargs)
        for sub in page.get("Subscriptions", []):
            if str(sub.get("SubscriptionArn", "")).startswith("arn:"):
                found.add(sub.get("Endpoint", "").lower())
        token = page.get("NextToken")
        if not token:
            return found    