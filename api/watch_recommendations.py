from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from api.database import get_db
from api.models import WatchRecord
from ml.recommender_v2 import recommend_watches


router = APIRouter(
    prefix="/watch-recommendations",
    tags=["Watch Recommendations"],
)


class RecommendationRequest(BaseModel):
    model_config = ConfigDict(
        extra="forbid",
        str_strip_whitespace=True,
    )

    brand: str = Field(min_length=1, max_length=64)
    condition: str = Field(min_length=1, max_length=64)
    dial: str = Field(min_length=1, max_length=32)
    case_material: str = Field(min_length=1, max_length=64)
    case_size_mm: float = Field(gt=0, le=100)
    strap_material: str = Field(min_length=1, max_length=64)
    movement: str = Field(min_length=1, max_length=64)
    accessories: str = Field(min_length=1, max_length=64)
    production_year: int = Field(ge=1800, le=2100)

    include_demo: bool = False


@router.post("/search")
def search_similar_watches(
    request: RecommendationRequest,
    db: Session = Depends(get_db),
):
    # 審査済みの時計だけを取得する
    statement = select(WatchRecord).where(
        WatchRecord.verification_status == "審査済み"
    )

    # 通常はデモ商品を含めない
    if not request.include_demo:
        statement = statement.where(
            WatchRecord.is_demo.is_(False)
        )

    watches = db.scalars(statement).all()

    features = [
        "brand",
        "condition",
        "dial",
        "case_material",
        "case_size_mm",
        "strap_material",
        "movement",
        "accessories",
        "production_year",
    ]

    candidates = []

    for watch in watches:
        item = {
            "id": watch.id,
            "model": watch.model,
            "reference": watch.reference,
            "price_yen": watch.price_yen,
            "is_demo": watch.is_demo,
        }

        for feature in features:
            item[feature] = getattr(watch, feature)

        candidates.append(item)

    query = request.model_dump(
        exclude={"include_demo"}
    )

    try:
        results = recommend_watches(
            query=query,
            candidates=candidates,
            limit=5,
        )

    except FileNotFoundError:
        raise HTTPException(
            status_code=503,
            detail="推薦モデルが見つかりません",
        )

    except ValueError as error:
        raise HTTPException(
            status_code=422,
            detail=str(error),
        )

    return {
        "success": True,
        "model": "VERITIME GMM V2",
        "training_data_type": "synthetic",
        "candidate_count": len(candidates),
        "recommended_count": len(results),
        "recommendations": results,
        "message": (
            "合成データで学習した実験用推薦モデルです。"
            "類似度は検証済みの確率ではありません。"
        ),
    }
