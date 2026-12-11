
from sqlalchemy import BigInteger, Boolean, Integer, String, Float, ForeignKey
from sqlalchemy.orm import Mapped, mapped_column
from sqlalchemy.dialects.mysql import MEDIUMBLOB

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

    dial: Mapped[str | None] = mapped_column(String(32), nullable=True)
    case_material: Mapped[str | None] = mapped_column(String(64), nullable=True)
    case_size_mm: Mapped[float | None] = mapped_column(Float, nullable=True)
    strap_material: Mapped[str | None] = mapped_column(String(64), nullable=True)
    movement: Mapped[str | None] = mapped_column(String(64), nullable=True)
    accessories: Mapped[str | None] = mapped_column(String(64), nullable=True)
    production_year: Mapped[int | None] = mapped_column(Integer, nullable=True)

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

    image_url: Mapped[str | None] = mapped_column(
        String(255),
        nullable=True,
    )


class WatchImageRecord(Base):
    __tablename__ = "watch_images"

    watch_id: Mapped[int] = mapped_column(
        ForeignKey("watches.id", ondelete="CASCADE"),
        primary_key=True,
    )

    mime_type: Mapped[str] = mapped_column(
        String(32),
        nullable=False,
    )

    image_data: Mapped[bytes] = mapped_column(
        MEDIUMBLOB,
        nullable=False,
    )
