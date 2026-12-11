
from contextlib import asynccontextmanager

from fastapi import Depends, FastAPI, HTTPException, File, Form, UploadFile, Response
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, ConfigDict, Field, ValidationError
from sqlalchemy import select
from sqlalchemy.orm import Session

from api.database import Base, SessionLocal, engine, get_db
from api.models import WatchRecord, WatchImageRecord
from api.order_models import OrderRecord
from api.orders import router as orders_router
from api.ai_explanation import router as ai_router
from api.market_search import router as market_search_router
from api.market_history import router as market_history_router
from api.market_ai import router as market_ai_router
from api.pricing import router as pricing_router
from api.watch_similarity import router as watch_similarity_router
from api.watch_recommendations import router as recommendations_router
from api.price_prediction import router as prediction_router
from api.firebase_auth import require_firebase_user


# ==========================================
# 1. Request Models
# ==========================================

class WatchCreate(BaseModel):
    model_config = ConfigDict(
        str_strip_whitespace=True,
        extra="forbid",
    )

    brand: str = Field(min_length=1, max_length=64)
    model: str = Field(min_length=1, max_length=128)
    reference: str = Field(min_length=1, max_length=100)
    price_yen: int = Field(gt=0)
    condition: str = Field(min_length=1, max_length=64)

    dial: str | None = Field(default=None, min_length=1, max_length=32)
    case_material: str | None = Field(default=None, min_length=1, max_length=64)
    case_size_mm: float | None = Field(default=None, gt=0, le=100)
    strap_material: str | None = Field(default=None, min_length=1, max_length=64)
    movement: str | None = Field(default=None, min_length=1, max_length=64)
    accessories: str | None = Field(default=None, min_length=1, max_length=64)
    production_year: int | None = Field(default=None, ge=1800, le=2100)


class WatchUpdate(BaseModel):
    model_config = ConfigDict(
        str_strip_whitespace=True,
        extra="forbid",
    )

    brand: str | None = Field(
        default=None, min_length=1, max_length=64
    )
    model: str | None = Field(
        default=None, min_length=1, max_length=128
    )
    reference: str | None = Field(
        default=None, min_length=1, max_length=100
    )
    price_yen: int | None = Field(
        default=None, gt=0
    )
    condition: str | None = Field(
        default=None, min_length=1, max_length=64
    )

    dial: str | None = Field(default=None, min_length=1, max_length=32)
    case_material: str | None = Field(default=None, min_length=1, max_length=64)
    case_size_mm: float | None = Field(default=None, gt=0, le=100)
    strap_material: str | None = Field(default=None, min_length=1, max_length=64)
    movement: str | None = Field(default=None, min_length=1, max_length=64)
    accessories: str | None = Field(default=None, min_length=1, max_length=64)
    production_year: int | None = Field(default=None, ge=1800, le=2100)


class WatchResponse(WatchCreate):
    model_config = ConfigDict(from_attributes=True)

    id: int
    verification_status: str
    is_demo: bool
    image_url: str | None = None


# ==========================================
# 2. Demo Data
# ==========================================

def seed_demo_watches():
    with SessionLocal() as db:
        existing = db.scalar(
            select(WatchRecord.id).limit(1)
        )

        if existing is not None:
            return

        db.add_all([
            WatchRecord(
                brand="ROLEX",
                model="Submariner Date",
                reference="126610LN",
                price_yen=1800000,
                condition="中古・良好",
                verification_status="審査済み",
                is_demo=True,
            ),
            WatchRecord(
                brand="OMEGA",
                model="Speedmaster Moonwatch",
                reference="310.30.42.50.01.001",
                price_yen=850000,
                condition="中古・美品",
                verification_status="審査中",
                is_demo=True,
            ),
            WatchRecord(
                brand="CARTIER",
                model="Santos de Cartier",
                reference="WSSA0018",
                price_yen=900000,
                condition="中古・良好",
                verification_status="未審査",
                is_demo=True,
            ),
        ])

        db.commit()


# ==========================================
# 3. Application Lifespan
# ==========================================

@asynccontextmanager
async def lifespan(app: FastAPI):
    Base.metadata.create_all(bind=engine)
    seed_demo_watches()
    yield


# ==========================================
# 4. FastAPI Application
# ==========================================

app = FastAPI(
    title="VERITIME API",
    version="0.3.0",
    lifespan=lifespan,
)


# ==========================================
# 5. Router Registration
# ==========================================

app.include_router(orders_router)
app.include_router(pricing_router)
app.include_router(ai_router)
app.include_router(market_search_router)
app.include_router(market_ai_router)
app.include_router(market_history_router)
app.include_router(watch_similarity_router)
app.include_router(recommendations_router)
app.include_router(prediction_router)


# ==========================================
# 6. CORS
# ==========================================

app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "https://veritime-frontend.vercel.app",
        "http://localhost:5173",
        "http://localhost:5174",
        "http://localhost:5175",
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# ==========================================
# 7. Health Check
# ==========================================

@app.get("/hello")
def hello():
    return {"message": "Hello from VERITIME!"}


# ==========================================
# 8. Watch APIs
# ==========================================

@app.get(
    "/watches",
    response_model=list[WatchResponse],
)
def get_watches(
    db: Session = Depends(get_db),
):
    return db.scalars(
        select(WatchRecord).order_by(WatchRecord.id)
    ).all()


@app.get(
    "/watches/mine",
    response_model=list[WatchResponse],
)
def get_my_watches(
    firebase_uid: str = Depends(require_firebase_user),
    db: Session = Depends(get_db),
):
    return db.scalars(
        select(WatchRecord)
        .where(WatchRecord.seller_uid == firebase_uid)
        .order_by(WatchRecord.id.desc())
    ).all()



MAX_WATCH_IMAGE_BYTES = 5 * 1024 * 1024


def detect_watch_image_mime(content: bytes) -> str | None:
    if content.startswith(b"\xff\xd8\xff"):
        return "image/jpeg"
    if content.startswith(b"\x89PNG\r\n\x1a\n"):
        return "image/png"
    if (
        len(content) >= 12
        and content[:4] == b"RIFF"
        and content[8:12] == b"WEBP"
    ):
        return "image/webp"
    return None


@app.post(
    "/watches/with-image",
    response_model=WatchResponse,
    status_code=201,
)
def create_watch_with_image(
    data: str = Form(...),
    image: UploadFile = File(...),
    firebase_uid: str = Depends(require_firebase_user),
    db: Session = Depends(get_db),
):
    try:
        watch_data = WatchCreate.model_validate_json(data)
    except ValidationError as exc:
        raise HTTPException(
            status_code=422,
            detail="商品情報の入力内容を確認してください",
        ) from exc

    try:
        image_bytes = image.file.read(MAX_WATCH_IMAGE_BYTES + 1)
    finally:
        image.file.close()

    if not image_bytes:
        raise HTTPException(status_code=400, detail="画像が空です")

    if len(image_bytes) > MAX_WATCH_IMAGE_BYTES:
        raise HTTPException(status_code=413, detail="画像は5MB以下にしてください")

    detected_mime = detect_watch_image_mime(image_bytes)

    if detected_mime is None:
        raise HTTPException(
            status_code=415,
            detail="JPEG・PNG・WebP形式の画像を選択してください",
        )

    if image.content_type not in (
        None, "application/octet-stream", detected_mime
    ):
        raise HTTPException(status_code=415, detail="画像形式が一致しません")

    watch = WatchRecord(
        **watch_data.model_dump(),
        seller_uid=firebase_uid,
        verification_status="未審査",
        is_demo=False,
    )

    try:
        db.add(watch)
        db.flush()

        db.add(
            WatchImageRecord(
                watch_id=watch.id,
                mime_type=detected_mime,
                image_data=image_bytes,
            )
        )

        watch.image_url = f"/watches/{watch.id}/image"

        db.commit()
        db.refresh(watch)

    except Exception:
        db.rollback()
        raise

    return watch


@app.get("/watches/{watch_id}/image")
def get_watch_image(
    watch_id: int,
    db: Session = Depends(get_db),
):
    image = db.get(WatchImageRecord, watch_id)

    if image is None:
        raise HTTPException(
            status_code=404,
            detail="商品画像が見つかりません",
        )

    return Response(
        content=image.image_data,
        media_type=image.mime_type,
        headers={"Cache-Control": "public, max-age=3600"},
    )


@app.get(
    "/watches/{watch_id}",
    response_model=WatchResponse,
)
def get_watch(
    watch_id: int,
    db: Session = Depends(get_db),
):
    watch = db.get(WatchRecord, watch_id)

    if watch is None:
        raise HTTPException(
            status_code=404,
            detail="時計が見つかりません",
        )

    return watch


@app.post(
    "/watches",
    response_model=WatchResponse,
    status_code=201,
)
def create_watch(
    data: WatchCreate,
    _firebase_uid: str = Depends(require_firebase_user),
    db: Session = Depends(get_db),
):
    watch = WatchRecord(
        **data.model_dump(),
        seller_uid=_firebase_uid,
        verification_status="未審査",
        is_demo=False,
    )

    db.add(watch)
    db.commit()
    db.refresh(watch)

    return watch


@app.patch(
    "/watches/{watch_id}",
    response_model=WatchResponse,
)
def update_watch(
    watch_id: int,
    data: WatchUpdate,
    firebase_uid: str = Depends(require_firebase_user),
    db: Session = Depends(get_db),
):
    watch = db.scalar(
        select(WatchRecord)
        .where(WatchRecord.id == watch_id)
        .with_for_update()
    )

    if watch is None or watch.seller_uid != firebase_uid:
        raise HTTPException(
            status_code=404,
            detail="編集できる出品が見つかりません",
        )

    active_order = db.scalar(
        select(OrderRecord.id)
        .where(
            OrderRecord.watch_id == watch_id,
            OrderRecord.status.in_(["pending", "accepted"]),
        )
        .limit(1)
    )

    if active_order is not None:
        raise HTTPException(
            status_code=409,
            detail="購入申し込みがある商品は編集できません",
        )

    updates = data.model_dump(exclude_unset=True)

    if not updates or any(
        value is None for value in updates.values()
    ):
        raise HTTPException(
            status_code=422,
            detail="有効な変更内容を指定してください",
        )

    for field, value in updates.items():
        setattr(watch, field, value)

    watch.verification_status = "未審査"

    db.commit()
    db.refresh(watch)

    return watch


@app.delete("/watches/{watch_id}")
def delete_watch(
    watch_id: int,
    firebase_uid: str = Depends(require_firebase_user),
    db: Session = Depends(get_db),
):
    watch = db.scalar(
        select(WatchRecord)
        .where(WatchRecord.id == watch_id)
        .with_for_update()
    )

    if watch is None or watch.seller_uid != firebase_uid:
        raise HTTPException(
            status_code=404,
            detail="削除できる出品が見つかりません",
        )

    existing_order = db.scalar(
        select(OrderRecord.id)
        .where(OrderRecord.watch_id == watch_id)
        .limit(1)
    )

    if existing_order is not None:
        raise HTTPException(
            status_code=409,
            detail="注文履歴がある商品は削除できません",
        )

    db.delete(watch)
    db.commit()

    return {"message": "出品を削除しました"}
