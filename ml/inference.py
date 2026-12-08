
"""
VERITIME Machine Learning Inference Engine

GMMによる時計属性のクラスタリングを担当する。
※合成データによる実験用モデル
※市場価格の予測には使用しない
"""

from functools import lru_cache
from pathlib import Path

import joblib
import numpy as np
import pandas as pd


# ==========================================
# 1. モデル設定
# ==========================================

MODEL_PATH = (
    Path(__file__).resolve().parent
    / "models"
    / "gmm_watch_similarity_model.joblib"
)

REQUIRED_FEATURES = [
    "condition",
    "dial",
    "accessories",
]


# ==========================================
# 2. モデル読み込み
# ==========================================

@lru_cache(maxsize=1)
def load_gmm_bundle():

    if not MODEL_PATH.exists():
        raise FileNotFoundError(
            f"GMM model not found: {MODEL_PATH}"
        )

    bundle = joblib.load(MODEL_PATH)

    if bundle["input_features"] != REQUIRED_FEATURES:
        raise ValueError(
            "GMM input features do not match."
        )

    return bundle


# ==========================================
# 3. 入力カテゴリ取得
# ==========================================

def get_allowed_categories():

    bundle = load_gmm_bundle()

    categories = {}

    for feature, values in zip(
        bundle["input_features"],
        bundle["encoder"].categories_,
    ):
        categories[feature] = [
            str(value) for value in values
        ]

    return categories


# ==========================================
# 4. 時計のクラスタ分類
# ==========================================

def predict_watch_cluster(
    condition: str,
    dial: str,
    accessories: str,
):

    bundle = load_gmm_bundle()

    input_data = {
        "condition": condition,
        "dial": dial,
        "accessories": accessories,
    }

    # 入力値の検証
    allowed = get_allowed_categories()

    for feature, value in input_data.items():

        if value not in allowed[feature]:
            raise ValueError(
                f"Invalid {feature}: {value}. "
                f"Allowed: {allowed[feature]}"
            )

    # DataFrameに変換
    raw_df = pd.DataFrame(
        [input_data],
        columns=bundle["input_features"],
    )

    # One-Hot Encoding
    encoded = bundle["encoder"].transform(
        raw_df
    )

    if hasattr(encoded, "toarray"):
        encoded = encoded.toarray()

    encoded = np.asarray(encoded)

    # PCA
    reduced = bundle["pca"].transform(
        encoded
    )

    # GMM分類
    gmm = bundle["gmm"]

    predicted_cluster = int(
        gmm.predict(reduced)[0]
    )

    probabilities = gmm.predict_proba(
        reduced
    )[0]

    confidence = float(
        probabilities[predicted_cluster]
    )

    return {
        "predicted_cluster": predicted_cluster,
        "confidence": confidence,
        "probabilities": {
            f"cluster_{i}": float(probability)
            for i, probability in enumerate(
                probabilities
            )
        },
        "model_name": bundle["model_name"],
        "model_type": "experimental_gmm",
        "training_data_type": (
            bundle["training_data_type"]
        ),
        "not_for_market_price_prediction": True,
    }


# ==========================================
# 5. モデル状態確認
# ==========================================

def get_gmm_status():

    bundle = load_gmm_bundle()

    return {
        "loaded": True,
        "model_name": bundle["model_name"],
        "n_components": bundle["n_components"],
        "input_features": bundle["input_features"],
        "training_data_type": (
            bundle["training_data_type"]
        ),
    }
