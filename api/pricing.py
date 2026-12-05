
from decimal import Decimal, ROUND_HALF_UP

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from api.database import get_db
from api.market_models import MarketPrice
from api.models import WatchRecord


router = APIRouter(tags=["Price Analysis"])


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
    message: str


@router.get(
    "/watches/{watch_id}/price-context",
    response_model=PriceContext,
)
def get_price_context(
    watch_id: int,
    db: Session = Depends(get_db),
):
    # 1. 出品されている時計を取得
    watch = db.get(WatchRecord, watch_id)

    if watch is None:
        raise HTTPException(
            status_code=404,
            detail="時計が見つかりません",
        )

    # 2. 同一ブランド・型番・状態の価格データを検索
    # 現段階では架空の販売提示価格だけを対象にする
    conditions = [
        MarketPrice.brand == watch.brand,
        MarketPrice.reference == watch.reference,
        MarketPrice.condition == watch.condition,
        MarketPrice.price_type == "asking",
        MarketPrice.is_demo.is_(True),
    ]

    # 3. MySQL上で価格を集計
    statement = select(
        func.count(MarketPrice.id),
        func.min(MarketPrice.price_yen),
        func.max(MarketPrice.price_yen),
        func.avg(MarketPrice.price_yen),
    ).where(*conditions)

    count, minimum, maximum, average = db.execute(
        statement
    ).one()

    count = int(count)

    # 4. 比較データが足りない場合
    if count < 3:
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
            is_demo=True,
            message="比較データが不足しています",
        )

    # 5. 平均価格を円単位に丸める
    avg_yen = int(
        Decimal(str(average)).quantize(
            Decimal("1"),
            rounding=ROUND_HALF_UP,
        )
    )

    # 6. 希望価格と平均価格の差を計算
    difference = watch.price_yen - avg_yen

    difference_percent = round(
        difference / avg_yen * 100,
        1,
    )

    # 7. 結果をReactに返す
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
        is_demo=True,
        message=(
            "市場価格テーブルに登録された"
            "開発用ダミーデータによる比較です。"
        ),
    )
