from datetime import date
from decimal import Decimal, ROUND_HALF_UP

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from api.database import get_db
from api.market_models import MarketPrice
from api.models import WatchRecord


router = APIRouter(tags=["Price Analysis"])

MIN_SAMPLES = 3


class PriceContext(BaseModel):
    watch_id: int
    reference: str
    asking_price_yen: int
    sample_count: int
    min_price_yen: int | None
    max_price_yen: int | None
    avg_price_yen: int | None
    difference_yen: int | None
    difference_percent: float | None
    sufficient_samples: bool
    is_demo: bool
    comparison_scope: str
    message: str
    price_type: str
    source_names: list[str]
    latest_observed_on: date | None


@router.get(
    "/watches/{watch_id}/price-context",
    response_model=PriceContext,
)
def get_price_context(
    watch_id: int,
    db: Session = Depends(get_db),
):
    watch = db.get(WatchRecord, watch_id)

    if watch is None:
        raise HTTPException(
            status_code=404,
            detail="時計が見つかりません",
        )

    # 実データを優先し、なければデモデータを参照
    # 2種類のデータは絶対に混ぜない
    for demo_flag in (False, True):
        conditions = [
            MarketPrice.brand == watch.brand,
            MarketPrice.reference == watch.reference,
            MarketPrice.price_type == "asking",
            MarketPrice.is_demo.is_(demo_flag),
        ]

        if not demo_flag and watch.condition.startswith("中古"):
            conditions.append(
                MarketPrice.condition.like("中古%")
            )
            comparison_scope = (
                "同一型番の中古品全般"
                "（状態・文字盤・付属品に違いがある可能性）"
            )
        else:
            conditions.append(
                MarketPrice.condition == watch.condition
            )
            comparison_scope = "同一型番・状態表記一致"

        statement = select(
            func.count(MarketPrice.id),
            func.min(MarketPrice.price_yen),
            func.max(MarketPrice.price_yen),
            func.avg(MarketPrice.price_yen),
            func.max(MarketPrice.observed_on),
        ).where(*conditions)

        (
            count,
            minimum,
            maximum,
            average,
            latest_date,
        ) = db.execute(statement).one()

        count = int(count)

        if count > 0:
            break

    source_names = list(
        db.scalars(
            select(MarketPrice.source_name)
            .where(*conditions)
            .distinct()
            .order_by(MarketPrice.source_name)
        ).all()
    )

    # 実データが1〜2件の場合でも、
    # ダミーデータに切り替えて平均を作らない
    if count < MIN_SAMPLES:
        return PriceContext(
            watch_id=watch.id,
            reference=watch.reference,
            asking_price_yen=watch.price_yen,
            sample_count=count,
            min_price_yen=None,
            max_price_yen=None,
            avg_price_yen=None,
            difference_yen=None,
            difference_percent=None,
            sufficient_samples=False,
            is_demo=demo_flag,
            comparison_scope=comparison_scope,
            message=(
                f"比較データが不足しています。"
                f"現在{count}件、最低{MIN_SAMPLES}件必要です。"
            ),
            price_type="asking",
            source_names=source_names,
            latest_observed_on=latest_date,
        )

    avg_yen = int(
        Decimal(str(average)).quantize(
            Decimal("1"),
            rounding=ROUND_HALF_UP,
        )
    )

    difference = watch.price_yen - avg_yen
    difference_percent = round(
        difference / avg_yen * 100,
        1,
    )

    if demo_flag:
        message = (
            "開発用の架空の販売提示価格による比較です。"
            "実際の市場相場ではありません。"
        )
    else:
        message = (
            "登録済みの実際の販売提示価格による参考比較です。"
            "成約価格や市場全体の相場を保証するものではありません。"
        )

    return PriceContext(
        watch_id=watch.id,
        reference=watch.reference,
        asking_price_yen=watch.price_yen,
        sample_count=count,
        min_price_yen=int(minimum),
        max_price_yen=int(maximum),
        avg_price_yen=avg_yen,
        difference_yen=difference,
        difference_percent=difference_percent,
        sufficient_samples=True,
        is_demo=demo_flag,
        comparison_scope=comparison_scope,
        message=message,
        price_type="asking",
        source_names=source_names,
        latest_observed_on=latest_date,
    )
