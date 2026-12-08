
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, ConfigDict, Field

from ml.inference import (
    get_gmm_status,
    predict_watch_cluster,
)


# ==========================================
# Router
# ==========================================

router = APIRouter(
    prefix="/watch-similarity",
    tags=["Watch Similarity"],
)


# ==========================================
# Request Schema
# ==========================================

class WatchSimilarityRequest(BaseModel):

    model_config = ConfigDict(
        str_strip_whitespace=True,
        extra="forbid",
    )

    condition: str = Field(
        min_length=1,
        max_length=64,
    )

    dial: str = Field(
        min_length=1,
        max_length=32,
    )

    accessories: str = Field(
        min_length=1,
        max_length=64,
    )


# ==========================================
# 1. Model Status API
# ==========================================

@router.get("/status")
def get_watch_similarity_status():

    try:
        return get_gmm_status()

    except FileNotFoundError as e:
        raise HTTPException(
            status_code=503,
            detail=str(e),
        )


# ==========================================
# 2. Watch Similarity Prediction API
# ==========================================

@router.post("/predict")
def predict_watch_similarity(
    request: WatchSimilarityRequest,
):

    try:

        result = predict_watch_cluster(
            condition=request.condition,
            dial=request.dial,
            accessories=request.accessories,
        )

        return {
            "success": True,
            "result": result,
        }

    except ValueError as e:

        raise HTTPException(
            status_code=422,
            detail=str(e),
        )

    except FileNotFoundError as e:

        raise HTTPException(
            status_code=503,
            detail=str(e),
        )
