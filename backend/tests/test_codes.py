from backend.common.codes import check_code, new_code, store_code


class FakeMeta:
    def __init__(self):
        self.rows = {}

    def put_item(self, Item, **kw):
        self.rows[Item["pk"]] = dict(Item)

    def get_item(self, Key):
        row = self.rows.get(Key["pk"])
        return {"Item": dict(row)} if row else {}

    def update_item(self, Key, UpdateExpression, ExpressionAttributeValues):
        self.rows[Key["pk"]]["tries"] += ExpressionAttributeValues[":one"]

    def delete_item(self, Key):
        self.rows.pop(Key["pk"], None)


def test_code_works_once():
    m = FakeMeta()
    store_code(m, "a@b.com", "123456", 1000)
    assert check_code(m, "a@b.com", "123456", 1100) is True
    assert check_code(m, "a@b.com", "123456", 1101) is False


def test_wrong_expired_and_locked_codes():
    m = FakeMeta()
    store_code(m, "a@b.com", "123456", 1000)
    assert check_code(m, "a@b.com", "000000", 1100) is False
    assert check_code(m, "a@b.com", "123456", 1601) is False  # expired after 10 minutes
    store_code(m, "a@b.com", "123456", 2000)
    for _ in range(5):
        assert check_code(m, "a@b.com", "999999", 2100) is False
    assert check_code(m, "a@b.com", "123456", 2100) is False  # locked after 5 wrong tries


def test_new_code_is_six_digits():
    for _ in range(20):
        c = new_code()
        assert len(c) == 6 and c.isdigit()