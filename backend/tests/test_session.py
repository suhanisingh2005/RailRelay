from backend.common.session import SESSION_TTL, check_session, new_session


class FakeMeta:
    def __init__(self):
        self.rows = {}

    def put_item(self, Item, **kw):
        self.rows[Item["pk"]] = dict(Item)

    def get_item(self, Key):
        row = self.rows.get(Key["pk"])
        return {"Item": dict(row)} if row else {}


def test_token_works_only_for_its_email_until_expiry():
    m = FakeMeta()
    token = new_session(m, "a@b.com", 1000)
    assert check_session(m, "a@b.com", token, 1500)
    assert not check_session(m, "other@b.com", token, 1500)
    assert not check_session(m, "a@b.com", token, 1000 + SESSION_TTL + 1)
    assert not check_session(m, "a@b.com", "wrong", 1500)
    assert not check_session(m, "a@b.com", None, 1500)
    assert all(token not in pk for pk in m.rows)  # only a hash is stored