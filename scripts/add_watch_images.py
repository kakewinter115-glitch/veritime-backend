from sqlalchemy import inspect, text

from api.database import engine
from api.models import WatchImageRecord

with engine.begin() as conn:
    inspector = inspect(conn)

    if not inspector.has_table("watches"):
        raise RuntimeError("watchesテーブルがありません")

    columns = {
        column["name"]
        for column in inspector.get_columns("watches")
    }

    if "image_url" not in columns:
        conn.execute(text(
            "ALTER TABLE watches "
            "ADD COLUMN image_url VARCHAR(255) NULL"
        ))
        print("image_urlカラムを追加しました")
    else:
        print("image_urlカラムは追加済みです")

    inspector = inspect(conn)

    if not inspector.has_table("watch_images"):
        WatchImageRecord.__table__.create(
            bind=conn,
            checkfirst=True,
        )
        print("watch_imagesテーブルを作成しました")
    else:
        required = {
            "watch_id",
            "mime_type",
            "image_data",
        }
        existing = {
            column["name"]
            for column in inspect(conn).get_columns("watch_images")
        }

        if not required.issubset(existing):
            raise RuntimeError(
                "watch_imagesテーブルの構造が想定と異なります"
            )

        print("watch_imagesテーブルは作成済みです")

    print("========== VERIFICATION ==========")

    for table in ("watches", "watch_images"):
        print(f"\n{table}")
        for column in inspect(conn).get_columns(table):
            print(
                column["name"],
                column["type"],
                "nullable=",
                column["nullable"],
            )

print("\nマイグレーション完了")
