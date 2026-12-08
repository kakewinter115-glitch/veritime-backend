
from datetime import date

from sqlalchemy import (
    BigInteger,
    Boolean,
    CheckConstraint,
    Date,
    Integer,
    String,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column

from api.database import Base


class MarketPrice(Base):
    __tablename__ = "market_prices"

    __table_args__ = (
        CheckConstraint(
            "price_yen > 0",
            name="ck_market_price_positive",
        ),
        CheckConstraint(
            "price_type IN ('asking', 'sold')",
            name="ck_market_price_type",
        ),
        UniqueConstraint(
            "source_name",
            "source_record_id",
            "price_type",
            "observed_on",
            name="uq_market_price_source",
        ),
    )

    id: Mapped[int] = mapped_column(
        Integer,
        primary_key=True,
        autoincrement=True,
    )

    brand: Mapped[str] = mapped_column(
        String(64),
        nullable=False,
    )

    model: Mapped[str] = mapped_column(
        String(128),
        nullable=False,
    )

    reference: Mapped[str] = mapped_column(
        String(100),
        nullable=False,
    )

    price_yen: Mapped[int] = mapped_column(
        BigInteger,
        nullable=False,
    )

    # asking = 販売提示価格
    # sold = 成約価格
    price_type: Mapped[str] = mapped_column(
        String(16),
        nullable=False,
    )

    condition: Mapped[str] = mapped_column(
        String(64),
        nullable=False,
    )

    # 文字盤などの仕様
    dial: Mapped[str | None] = mapped_column(
        String(64),
        nullable=True,
    )

    # 箱・保証書など
    accessories: Mapped[str | None] = mapped_column(
        String(128),
        nullable=True,
    )

    # データの出典
    source_name: Mapped[str] = mapped_column(
        String(100),
        nullable=False,
    )

    source_record_id: Mapped[str] = mapped_column(
        String(255),
        nullable=False,
    )

    # 価格の観測日または成約日
    observed_on: Mapped[date] = mapped_column(
        Date,
        nullable=False,
    )

    is_demo: Mapped[bool] = mapped_column(
        Boolean,
        nullable=False,
        default=False,
    )
