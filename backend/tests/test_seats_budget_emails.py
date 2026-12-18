import json

import pytest
from botocore.exceptions import ClientError

from backend.common.budget import BudgetExceeded, spend_one, try_cooldown
from backend.common.emails import confirmed_emails, mask, normalize, subscribe, subscription_status
from backend.common.seats import pick_class, summarize

CAL = {"success": True, "data": {"calendar": [
    {"date": "2026-12-16", "status": "AVAILABLE 12", "statusCode": "AVAILABLE", "isAvailable": True, "availableSeats": 12},
    {"date": "2026-12-17", "status": "WL 25/WL 12", "statusCode": "WAITLIST", "isAvailable": False},
    {"date": "2026-12-18", "status": "RAC 5", "statusCode": "RAC", "isAvailable": False},
    {"date": "2026-12-19", "status": "REGRET", "statusCode": "REGRET", "isAvailable": False},
]}}


def test_pick_class():
    assert pick_class(["CC"], "3A") == "CC"
    assert pick_class(["SL", "3A", "2A"], "2A") == "2A"
    assert pick_class(["EC", "CC"], "3A") == "CC"
    assert pick_class([], "3A") == "3A"
    assert pick_class(None, "SL") == "SL"


def test_seat_summaries():
    assert summarize(CAL, "2026-12-16") == {"kind": "available", "label": "AVAILABLE - 12 seats"}
    assert summarize(CAL, "2026-12-17") == {"kind": "waitlist", "label": "WL 25/WL 12"}
    assert summarize(CAL, "2026-12-18")["kind"] == "rac"
    assert summarize(CAL, "2026-12-19")["kind"] == "unavailable"
    assert summarize(CAL, "2026-12-30")["kind"] == "unknown"
    assert summarize(None, "2026-12-16")["kind"] == "unknown"
    assert summarize({"success": False}, "2026-12-16")["kind"] == "unknown"


def _err(code):
    return ClientError({"Error": {"Code": code, "Message": "x"}}, "Op")


class FakeTable:
    def __init__(self, fail=None):
        self.fail, self.calls = fail, []

    def update_item(self, **kw):
        self.calls.append(kw)
        if self.fail:
            raise _err(self.fail)

    put_item = update_item


def test_budget_counts_then_stops():
    t = FakeTable()
    spend_one(t, limit=5)
    assert t.calls[0]["Key"]["pk"].startswith("budget#")
    with pytest.raises(BudgetExceeded):
        spend_one(FakeTable("ConditionalCheckFailedException"), limit=5)
    with pytest.raises(ClientError):
        spend_one(FakeTable("ProvisionedThroughputExceededException"), limit=5)


def test_cooldown():
    assert try_cooldown(FakeTable(), "email#a@b.com", 60) is True
    assert try_cooldown(FakeTable("ConditionalCheckFailedException"), "email#a@b.com", 60) is False


class FakeSNS:
    def __init__(self, pages):
        self.pages, self.subscribed = pages, []

    def list_subscriptions_by_topic(self, TopicArn, NextToken=None):
        i = int(NextToken or 0)
        out = {"Subscriptions": self.pages[i]}
        if i + 1 < len(self.pages):
            out["NextToken"] = str(i + 1)
        return out

    def subscribe(self, **kw):
        self.subscribed.append(kw)


def test_normalize_and_mask():
    assert normalize("  Suhani@Gmail.com ") == "suhani@gmail.com"
    assert normalize("nope") is None and normalize("a@b") is None
    assert mask("suhani@gmail.com") == "s***@gmail.com"


def test_subscription_status_across_pages():
    sns = FakeSNS([
        [{"Endpoint": "x@y.com", "SubscriptionArn": "arn:aws:sns:r:1:t:abc"}],
        [{"Endpoint": "A@b.com", "SubscriptionArn": "PendingConfirmation"}],
    ])
    assert subscription_status(sns, "t", "x@y.com") == "confirmed"
    assert subscription_status(sns, "t", "a@b.com") == "pending"
    assert subscription_status(sns, "t", "z@z.com") == "none"


def test_subscribe_sets_recipient_filter():
    sns = FakeSNS([[]])
    subscribe(sns, "t", "a@b.com")
    policy = json.loads(sns.subscribed[0]["Attributes"]["FilterPolicy"])
    assert sns.subscribed[0]["Protocol"] == "email" and policy == {"recipient": ["a@b.com"]}

def test_confirmed_emails_skips_pending():
    sns = FakeSNS([[{"Endpoint": "A@b.com", "SubscriptionArn": "arn:aws:sns:r:1:t:abc"}],
                   [{"Endpoint": "c@d.com", "SubscriptionArn": "PendingConfirmation"}]])
    assert confirmed_emails(sns, "t") == {"a@b.com"}    