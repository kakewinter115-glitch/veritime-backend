
from sqlalchemy import BigInteger, Boolean, Integer, String
from sqlalchemy.orm import Mapped, mapped_column

from api.database import Base


class WatchRecord(Base):
    __tablename__ = "watches"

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

    condition: Mapped[str] = mapped_column(
        String(64),
        nullable=False,
    )

    verification_status: Mapped[str] = mapped_column(
        String(32),
        nullable=False,
        default="未審査",
    )

    seller_uid: Mapped[str | None] = mapped_column(
        String(128),
        nullable=True,
        index=True,
    )

    is_demo: Mapped[bool] = mapped_column(
        Boolean,
        nullable=False,
        default=False,
    )
