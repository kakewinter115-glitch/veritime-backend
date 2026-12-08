import argparse

from sqlalchemy import inspect, text

from api.database import engine
from api.market_models import MarketPrice


parser = argparse.ArgumentParser()
parser.add_argument("--apply", action="store_true")
args = parser.parse_args()

WATCH_COLUMNS = {
    "dial": "VARCHAR(32) NULL",
    "case_material": "VARCHAR(64) NULL",
    "case_size_mm": "FLOAT NULL",
    "strap_material": "VARCHAR(64) NULL",
    "movement": "VARCHAR(64) NULL",
    "accessories": "VARCHAR(64) NULL",
    "production_year": "INT NULL",
}

with engine.begin() as conn:
    inspector = inspect(conn)

    if conn.dialect.name != "mysql":
        raise RuntimeError("MySQL専用スクリプトです")

    database = conn.scalar(text("SELECT DATABASE()"))
    print("対象DB:", database)
    print("実行モード:", "APPLY" if args.apply else "DRY RUN")

    if not inspector.has_table("watches"):
        raise RuntimeError("watchesテーブルがありません")

    existing = {
        column["name"]
        for column in inspector.get_columns("watches")
    }

    additions = []

    for name, definition in WATCH_COLUMNS.items():
        if name in existing:
            print(f"[OK] {name}: 追加済み")
        else:
            additions.append(
                f"ADD COLUMN `{name}` {definition}"
            )
            print(f"[MISSING] {name}")

    if additions:
        sql = "ALTER TABLE watches " + ", ".join(additions)
        print(sql)

        if args.apply:
            conn.execute(text(sql))
            print("追加カラムの移行完了")
    else:
        print("watches: 変更不要")

    market_table = MarketPrice.__tablename__

    expected = [
        "source_name",
        "source_record_id",
        "price_type",
        "observed_on",
    ]

    if inspector.has_table(market_table):
        indexes = inspect(conn).get_indexes(market_table)

        target = next(
            (
                index for index in indexes
                if index["name"] == "uq_market_price_source"
            ),
            None,
        )

        if (
            target
            and target["unique"]
            and target["column_names"] == expected
        ):
            print("[OK] market_prices: ユニーク制約設定済み")

        elif (
            target
            and target["unique"]
            and target["column_names"] == expected[:-1]
        ):
            sql = (
                "ALTER TABLE market_prices "
                "DROP INDEX uq_market_price_source, "
                "ADD UNIQUE INDEX uq_market_price_source "
                "(source_name, source_record_id, "
                "price_type, observed_on)"
            )

            print("[MISSING] market_prices: 制約の更新が必要")
            print(sql)

            if args.apply:
                conn.execute(text(sql))
                print("ユニーク制約の更新完了")
        else:
            raise RuntimeError("想定外のインデックス構成です")

    else:
        print(f"{market_table}: テーブル未作成")

    print("\n確認完了")

    if not args.apply:
        print("DBへの変更は行っていません")
