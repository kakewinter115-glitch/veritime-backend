from collections import defaultdict
from datetime import date, datetime, timezone
from decimal import Decimal, ROUND_HALF_UP
from statistics import median
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.orm import Session

from api.database import get_db
from api.market_models import MarketPrice


router = APIRouter(
    prefix="/market",
    tags=["Market History"],
)


class DailyMarketHistory(BaseModel):
    observed_on: date
    price_type: Literal["asking", "sold"]
    sample_count: int
    min_price_yen: int
    max_price_yen: int
    avg_price_yen: int
    median_price_yen: int


class MarketHistoryResponse(BaseModel):
    brand: str
    reference: str
    is_demo: bool
    price_type: Literal["asking", "sold"] | None
    sample_count: int
    generated_at: datetime
    history: list[DailyMarketHistory]
    message: str


@router.get(
    "/history",
    response_model=MarketHistoryResponse,
)
def get_market_history(
    brand: str = Query(min_length=2, max_length=64),
    reference: str = Query(min_length=1, max_length=100),
    price_type: Literal["asking", "sold"] | None = None,
    is_demo: bool = Query(default=False),
    start_date: date | None = None,
    end_date: date | None = None,
    db: Session = Depends(get_db),
):
    brand = brand.strip()
    reference = reference.strip()

    if not brand or not reference:
        raise HTTPException(
            status_code=422,
            detail="ブランドと型番を指定してください",
        )

    if (
        start_date is not None
        and end_date is not None
        and start_date > end_date
    ):
        raise HTTPException(
            status_code=422,
            detail="開始日は終了日以前にしてください",
        )

    statement = (
        select(MarketPrice)
        .where(
            MarketPrice.brand == brand,
            MarketPrice.reference == reference,
            MarketPrice.is_demo == is_demo,
        )
    )

    if price_type is not None:
        statement = statement.where(
            MarketPrice.price_type == price_type
        )

    if start_date is not None:
        statement = statement.where(
            MarketPrice.observed_on >= start_date
        )

    if end_date is not None:
        statement = statement.where(
            MarketPrice.observed_on <= end_date
        )

    statement = statement.order_by(
        MarketPrice.observed_on.asc(),
        MarketPrice.id.asc(),
    )

    records = db.scalars(statement).all()

    # 日付と価格種別ごとに価格をまとめる
    grouped = defaultdict(list)

    for record in records:
        key = (
            record.observed_on,
            record.price_type,
        )
        grouped[key].append(record.price_yen)

    history = []

    for (observed_on, kind), prices in sorted(
        grouped.items()
    ):
        sorted_prices = sorted(prices)

        average = int(
            (
                Decimal(sum(prices))
                / Decimal(len(prices))
            ).quantize(
                Decimal("1"),
                rounding=ROUND_HALF_UP,
            )
        )

        median_price = int(
            Decimal(str(median(prices))).quantize(
                Decimal("1"),
                rounding=ROUND_HALF_UP,
            )
        )

        history.append(
            DailyMarketHistory(
                observed_on=observed_on,
                price_type=kind,
                sample_count=len(prices),
                min_price_yen=sorted_prices[0],
                max_price_yen=sorted_prices[-1],
                avg_price_yen=average,
                median_price_yen=median_price,
            )
        )

    total_count = sum(
        len(prices)
        for prices in grouped.values()
    )

    if is_demo:
        message = (
            "デモデータです。実際の市場相場や"
            "成約実績として扱わないでください。"
        )
    elif total_count == 0:
        message = (
            "条件に一致する実データはまだ登録されていません。"
        )
    else:
        message = (
            "実データのみを集計しています。"
            "askingは販売提示価格、soldは成約価格です。"
        )

    return MarketHistoryResponse(
        brand=brand,
        reference=reference,
        is_demo=is_demo,
        price_type=price_type,
        sample_count=total_count,
        generated_at=datetime.now(timezone.utc),
        history=history,
        message=message,
    )
