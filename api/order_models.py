from datetime import datetime

from sqlalchemy import BigInteger, DateTime, Integer, String, func
from sqlalchemy.orm import Mapped, mapped_column

from api.database import Base


class OrderRecord(Base):
    __tablename__ = "orders"

    id: Mapped[int] = mapped_column(
        Integer, primary_key=True, autoincrement=True
    )

    watch_id: Mapped[int] = mapped_column(
        Integer, nullable=False, index=True
    )

    buyer_uid: Mapped[str] = mapped_column(
        String(128), nullable=False, index=True
    )

    seller_uid: Mapped[str] = mapped_column(
        String(128), nullable=False, index=True
    )

    price_yen: Mapped[int] = mapped_column(
        BigInteger, nullable=False
    )

    status: Mapped[str] = mapped_column(
        String(20), nullable=False, server_default="pending"
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime, nullable=False, server_default=func.now()
    )
