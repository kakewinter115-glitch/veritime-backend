
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy import (
    BigInteger,
    Boolean,
    Integer,
    String,
    func,
    select,
)
from sqlalchemy.orm import Mapped, Session, mapped_column

from api.database import Base, SessionLocal, get_db
from api.models import WatchRecord


router = APIRouter(tags=["Price Analysis"])


# 比較価格を保存するテーブル
class PriceObservation(Base):
    __tablename__ = "price_observations"

    id: Mapped[int] = mapped_column(
        Integer,
        primary_key=True,
        autoincrement=True,
    )

    brand: Mapped[str] = mapped_column(String(64))
    reference: Mapped[str] = mapped_column(String(100))
    price_yen: Mapped[int] = mapped_column(BigInteger)

    # 今回は比較用の架空データ
    is_demo: Mapped[bool] = mapped_column(
        Boolean,
        default=True,
        nullable=False,
    )


# APIが返すデータの形式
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


# 開発用の比較価格を3件登録
def seed_demo_prices():
    with SessionLocal() as db:
        existing = db.scalar(
            select(PriceObservation.id)
            .where(
                PriceObservation.brand == "ROLEX",
                PriceObservation.reference == "126334",
                PriceObservation.is_demo.is_(True),
            )
            .limit(1)
        )

        if existing is not None:
            return

        prices = [1320000, 1470000, 1620000]

        for price in prices:
            db.add(
                PriceObservation(
                    brand="ROLEX",
                    reference="126334",
                    price_yen=price,
                    is_demo=True,
                )
            )

        db.commit()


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

    # 同一ブランド・同一型番の比較価格を検索
    # 現段階では開発用の架空データのみを対象とする
    statement = select(
        func.count(PriceObservation.id),
        func.min(PriceObservation.price_yen),
        func.max(PriceObservation.price_yen),
        func.avg(PriceObservation.price_yen),
    ).where(
        PriceObservation.brand == watch.brand,
        PriceObservation.reference == watch.reference,
        PriceObservation.is_demo.is_(True),
    )

    count, minimum, maximum, average = db.execute(
        statement
    ).one()

    count = int(count)

    # 比較データが3件未満なら評価を表示しない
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

    avg_yen = int(round(average))
    difference = watch.price_yen - avg_yen

    difference_percent = round(
        difference / avg_yen * 100,
        1,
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
        is_demo=True,
        message="開発用ダミーデータによる価格比較です",
    )
