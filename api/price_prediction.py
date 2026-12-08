import logging

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy.orm import Session

from api.database import get_db
from api.models import WatchRecord
from ml.price_predictor import FEATURES, predict_price


logger = logging.getLogger(__name__)

router = APIRouter(
    prefix="/watches",
    tags=["Price Prediction"],
)


class PricePredictionResponse(BaseModel):
    watch_id: int
    available: bool
    predicted_price_yen: int | None
    model_version: str
    is_synthetic: bool
    message: str


@router.get(
    "/{watch_id}/price-prediction",
    response_model=PricePredictionResponse,
)
def get_price_prediction(
    watch_id: int,
    db: Session = Depends(get_db),
):
    watch = db.get(WatchRecord, watch_id)

    if watch is None:
        raise HTTPException(
            status_code=404,
            detail="時計が見つかりません",
        )

    features = {
        key: getattr(watch, key, None)
        for key in FEATURES
    }

    try:
        result = predict_price(
            features,
            is_demo=watch.is_demo,
        )

    except Exception:
        logger.exception("Price prediction failed")

        raise HTTPException(
            status_code=503,
            detail="現在、価格予測を利用できません",
        )

    return {
        "watch_id": watch_id,
        **result,
    }
