from types import SimpleNamespace

from fastapi import HTTPException

from api.main import (
    WatchUpdate,
    update_watch,
    delete_watch,
)


class FakeDB:
    def __init__(self):
        self.watch = SimpleNamespace(
            id=123,
            seller_uid="test-user-A",
            brand="ROLEX",
            model="Test Watch",
            reference="TEST-001",
            price_yen=100000,
            condition="中古",
            verification_status="未審査",
        )
        self.deleted = False
        self.commits = 0

    def get(self, model, watch_id):
        return self.watch if watch_id == 123 else None

    def commit(self):
        self.commits += 1

    def refresh(self, item):
        pass

    def delete(self, item):
        self.deleted = True


def expect_404(action):
    try:
        action()
    except HTTPException as exc:
        assert exc.status_code == 404
    else:
        raise AssertionError("他人の操作が許可されました")


# 他人による編集
db = FakeDB()
expect_404(lambda: update_watch(
    watch_id=123,
    data=WatchUpdate(price_yen=999999),
    firebase_uid="test-user-B",
    db=db,
))
assert db.watch.price_yen == 100000
assert db.commits == 0
print("他人による編集: 拒否成功")

# 他人による削除
db = FakeDB()
expect_404(lambda: delete_watch(
    watch_id=123,
    firebase_uid="test-user-B",
    db=db,
))
assert not db.deleted
assert db.commits == 0
print("他人による削除: 拒否成功")

# 本人による編集
db = FakeDB()
update_watch(
    watch_id=123,
    data=WatchUpdate(price_yen=120000),
    firebase_uid="test-user-A",
    db=db,
)
assert db.watch.price_yen == 120000
assert db.commits == 1
print("本人による編集: 成功")

# 本人による削除
db = FakeDB()
delete_watch(
    watch_id=123,
    firebase_uid="test-user-A",
    db=db,
)
assert db.deleted
assert db.commits == 1
print("本人による削除: 成功")

print("出品者権限テスト: 全件合格")
