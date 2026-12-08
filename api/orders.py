from typing import Literal
from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import select, update
from sqlalchemy.orm import Session

from api.database import get_db
from api.firebase_auth import require_firebase_user
from api.models import WatchRecord
from api.order_models import OrderRecord


router = APIRouter(tags=["orders"])


class OrderCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")
    watch_id: int = Field(gt=0)


class OrderResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    watch_id: int
    price_yen: int
    status: str
    created_at: datetime


@router.post("/orders", response_model=OrderResponse, status_code=201)
def create_order(
    data: OrderCreate,
    firebase_uid: str = Depends(require_firebase_user),
    db: Session = Depends(get_db),
):
    # 同じ商品への同時申し込みを順番に処理する
    watch = db.scalar(
        select(WatchRecord)
        .where(WatchRecord.id == data.watch_id)
        .with_for_update()
    )

    if watch is None:
        raise HTTPException(404, "商品が見つかりません")

    if watch.is_demo or not watch.seller_uid:
        raise HTTPException(409, "この商品は購入申し込みできません")

    if watch.seller_uid == firebase_uid:
        raise HTTPException(403, "自分の商品は購入できません")

    accepted = db.scalar(
        select(OrderRecord.id).where(
            OrderRecord.watch_id == watch.id,
            OrderRecord.status == "accepted",
        ).limit(1)
    )
    if accepted is not None:
        raise HTTPException(409, "この商品は受付を終了しています")

    duplicate = db.scalar(
        select(OrderRecord.id).where(
            OrderRecord.watch_id == watch.id,
            OrderRecord.buyer_uid == firebase_uid,
            OrderRecord.status == "pending",
        ).limit(1)
    )
    if duplicate is not None:
        raise HTTPException(409, "すでに購入申し込み済みです")

    order = OrderRecord(
        watch_id=watch.id,
        buyer_uid=firebase_uid,
        seller_uid=watch.seller_uid,
        price_yen=watch.price_yen,
        status="pending",
    )

    db.add(order)
    db.commit()
    db.refresh(order)
    return order


@router.get("/orders/mine", response_model=list[OrderResponse])
def get_my_orders(
    firebase_uid: str = Depends(require_firebase_user),
    db: Session = Depends(get_db),
):
    return db.scalars(
        select(OrderRecord)
        .where(OrderRecord.buyer_uid == firebase_uid)
        .order_by(OrderRecord.created_at.desc(), OrderRecord.id.desc())
    ).all()


@router.get("/orders/received", response_model=list[OrderResponse])
def get_received_orders(
    firebase_uid: str = Depends(require_firebase_user),
    db: Session = Depends(get_db),
):
    return db.scalars(
        select(OrderRecord)
        .where(OrderRecord.seller_uid == firebase_uid)
        .order_by(OrderRecord.created_at.desc(), OrderRecord.id.desc())
    ).all()



class OrderDecision(BaseModel):
    model_config = ConfigDict(extra="forbid")
    status: Literal["accepted", "rejected"]


@router.patch("/orders/{order_id}", response_model=OrderResponse)
def decide_order(
    order_id: int,
    data: OrderDecision,
    firebase_uid: str = Depends(require_firebase_user),
    db: Session = Depends(get_db),
):
    watch_id = db.scalar(
        select(OrderRecord.watch_id)
        .where(OrderRecord.id == order_id)
    )

    if watch_id is None:
        raise HTTPException(404, "購入申し込みが見つかりません")

    # 商品の行をロックし、同時承認を防ぐ
    watch = db.scalar(
        select(WatchRecord)
        .where(WatchRecord.id == watch_id)
        .with_for_update()
    )

    if watch is None or watch.seller_uid != firebase_uid:
        raise HTTPException(404, "処理できる購入申し込みが見つかりません")

    order = db.scalar(
        select(OrderRecord)
        .where(OrderRecord.id == order_id)
        .with_for_update()
        .execution_options(populate_existing=True)
    )

    if order is None or order.seller_uid != firebase_uid:
        raise HTTPException(404, "処理できる購入申し込みが見つかりません")

    if order.status != "pending":
        raise HTTPException(409, "この申し込みは処理済みです")

    if data.status == "accepted":
        accepted_id = db.scalar(
            select(OrderRecord.id)
            .where(
                OrderRecord.watch_id == watch.id,
                OrderRecord.status == "accepted",
            )
            .with_for_update()
        )

        if accepted_id is not None:
            raise HTTPException(409, "この商品には承認済みの注文があります")

        # 同じ商品へのほかの申し込みを拒否
        db.execute(
            update(OrderRecord)
            .where(
                OrderRecord.watch_id == watch.id,
                OrderRecord.id != order.id,
                OrderRecord.status == "pending",
            )
            .values(status="rejected")
        )

    order.status = data.status
    db.commit()
    db.refresh(order)
    return order
