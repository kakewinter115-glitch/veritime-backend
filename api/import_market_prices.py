
import argparse
import csv
import io
import sys
from datetime import date

from sqlalchemy import select

from api.database import SessionLocal, engine
from api.market_models import MarketPrice


REQUIRED_COLUMNS = {
    "brand",
    "model",
    "reference",
    "price_yen",
    "price_type",
    "condition",
    "source_name",
    "source_record_id",
    "observed_on",
}


def main():
    parser = argparse.ArgumentParser(
        description="Import market prices from CSV"
    )

    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--demo", action="store_true")
    mode.add_argument(
        "--real-confirmed",
        action="store_true",
        help="Use only for verified, authorized real data",
    )

    args = parser.parse_args()

    stream = io.TextIOWrapper(
        sys.stdin.buffer,
        encoding="utf-8-sig",
    )
    reader = csv.DictReader(stream)

    missing = REQUIRED_COLUMNS - set(reader.fieldnames or [])

    if missing:
        raise ValueError(
            f"Missing columns: {sorted(missing)}"
        )

    records = []
    seen = set()

    for line_number, row in enumerate(reader, start=2):
        price = int(row["price_yen"])
        price_type = row["price_type"].strip()

        if price <= 0:
            raise ValueError(
                f"Line {line_number}: price must be positive"
            )

        if price_type not in {"asking", "sold"}:
            raise ValueError(
                f"Line {line_number}: invalid price_type"
            )

        source_name = row["source_name"].strip()
        source_id = row["source_record_id"].strip()

        observed_on = date.fromisoformat(
            row["observed_on"].strip()
        )

        key = (
            source_name,
            source_id,
            price_type,
            observed_on,
        )

        if key in seen:
            raise ValueError(
                f"Line {line_number}: duplicate source record"
            )

        seen.add(key)

        record = MarketPrice(
            brand=row["brand"].strip(),
            model=row["model"].strip(),
            reference=row["reference"].strip(),
            price_yen=price,
            price_type=price_type,
            condition=row["condition"].strip(),
            dial=(row.get("dial") or "").strip() or None,
            accessories=(
                (row.get("accessories") or "").strip() or None
            ),
            source_name=source_name,
            source_record_id=source_id,
            observed_on=observed_on,
            is_demo=args.demo,
        )

        for field in (
            "brand", "model", "reference",
            "condition", "source_name", "source_record_id",
        ):
            if not getattr(record, field):
                raise ValueError(
                    f"Line {line_number}: {field} is empty"
                )

        records.append(record)

    MarketPrice.__table__.create(
        bind=engine,
        checkfirst=True,
    )

    inserted = 0
    skipped = 0

    with SessionLocal() as db:
        for record in records:
            existing = db.scalar(
                select(MarketPrice.id).where(
                    MarketPrice.source_name
                    == record.source_name,
                    MarketPrice.source_record_id
                    == record.source_record_id,
                    MarketPrice.price_type
                    == record.price_type,
                    MarketPrice.observed_on
                    == record.observed_on,
                )
            )

            if existing is not None:
                skipped += 1
                continue

            db.add(record)
            inserted += 1

        db.commit()

    print(f"Imported: {inserted}")
    print(f"Skipped duplicates: {skipped}")
    print(f"Demo data: {args.demo}")


if __name__ == "__main__":
    main()
