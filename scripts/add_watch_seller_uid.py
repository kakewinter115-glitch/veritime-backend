from sqlalchemy import inspect, text
from api.database import engine

with engine.begin() as conn:
    inspector = inspect(conn)

    if not inspector.has_table("watches"):
        raise RuntimeError("watchesテーブルがありません")

    columns = {
        column["name"]
        for column in inspector.get_columns("watches")
    }

    if "seller_uid" not in columns:
        conn.execute(text(
            "ALTER TABLE watches "
            "ADD COLUMN seller_uid VARCHAR(128) NULL"
        ))
        print("seller_uidカラムを追加しました")
    else:
        print("seller_uidカラムは追加済みです")

    indexes = {
        index["name"]
        for index in inspect(conn).get_indexes("watches")
    }

    if "ix_watches_seller_uid" not in indexes:
        conn.execute(text(
            "CREATE INDEX ix_watches_seller_uid "
            "ON watches (seller_uid)"
        ))
        print("検索用インデックスを追加しました")
    else:
        print("インデックスは作成済みです")

    count = conn.scalar(text(
        "SELECT COUNT(*) FROM watches"
    ))

    print("現在の時計データ件数:", count)

print("MySQLの変更が完了しました")
