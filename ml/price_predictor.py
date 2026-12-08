from functools import lru_cache
from pathlib import Path

import joblib
import numpy as np
import pandas as pd


MODEL_PATH = (
    Path(__file__).resolve().parent
    / "models"
    / "xgboost_price_model_v2.joblib"
)

MODEL_VERSION = "xgboost-v2"

FEATURES = [
    "brand",
    "model",
    "reference",
    "condition",
    "dial",
    "accessories",
]


@lru_cache(maxsize=1)
def load_model():
    artifact = joblib.load(MODEL_PATH)

    if (
        artifact["model_version"] != MODEL_VERSION
        or artifact["is_synthetic"] is not True
        or artifact["features"] != FEATURES
    ):
        raise ValueError("Invalid model metadata")

    return artifact


def unavailable(reason):
    return {
        "available": False,
        "predicted_price_yen": None,
        "model_version": MODEL_VERSION,
        "is_synthetic": True,
        "message": reason,
    }


def predict_price(features, *, is_demo):
    if not is_demo:
        return unavailable(
            "現在はデモ商品専用の実験モデルです。"
        )

    values = {}

    for key in FEATURES:
        value = features.get(key)

        if not isinstance(value, str) or not value.strip():
            return unavailable(
                f"予測に必要な情報が不足しています: {key}"
            )

        values[key] = value.strip()

    artifact = load_model()

    product_keys = [
        "brand", "model", "reference", "dial"
    ]

    supported = any(
        all(
            values[key] == product[key]
            for key in product_keys
        )
        for product in artifact["supported_products"]
    )

    if not supported:
        return unavailable(
            "学習対象外のブランド・型番・仕様です。"
        )

    if values["condition"] not in artifact["conditions"]:
        return unavailable(
            "学習対象外の商品状態です。"
        )

    if values["accessories"] not in artifact["accessories"]:
        return unavailable(
            "学習対象外の付属品条件です。"
        )

    sample = pd.DataFrame(
        [values],
        columns=FEATURES,
    )

    prediction = float(
        artifact["model"].predict(sample)[0]
    )

    if not np.isfinite(prediction) or prediction <= 0:
        return unavailable(
            "有効な予測価格を算出できませんでした。"
        )

    return {
        "available": True,
        "predicted_price_yen": round(prediction),
        "model_version": MODEL_VERSION,
        "is_synthetic": True,
        "message": (
            "合成データで学習した実験的な参考価格です。"
            "実際の市場相場や適正価格を保証するものではありません。"
            "最終的な出品価格は出品者が自由に決定できます。"
        ),
    }
