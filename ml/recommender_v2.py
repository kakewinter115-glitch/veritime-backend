from functools import lru_cache
from pathlib import Path

import joblib
import numpy as np
import pandas as pd


MODEL_PATH = (
    Path(__file__).resolve().parent
    / "models"
    / "gmm_watch_recommender_v2.joblib"
)

FEATURES = [
    "brand", "condition", "dial",
    "case_material", "case_size_mm",
    "strap_material", "movement",
    "accessories", "production_year",
]

WEIGHTS = {
    "brand": 4.0,
    "condition": 2.0,
    "dial": 2.0,
    "case_material": 2.0,
    "case_size_mm": 2.0,
    "strap_material": 1.0,
    "movement": 2.0,
    "accessories": 1.0,
    "production_year": 1.0,
}


@lru_cache(maxsize=1)
def load_model():
    if not MODEL_PATH.exists():
        raise FileNotFoundError(
            f"GMM V2 model not found: {MODEL_PATH}"
        )

    bundle = joblib.load(MODEL_PATH)

    if bundle["input_features"] != FEATURES:
        raise ValueError("GMM V2 features do not match")

    return bundle


def attribute_similarity(query, candidate):
    total = 0.0
    matched = []
    differences = []

    for feature, weight in WEIGHTS.items():
        a = query[feature]
        b = candidate[feature]

        if feature == "case_size_mm":
            difference = abs(float(a) - float(b))
            score = max(0.0, 1.0 - difference / 10.0)

        elif feature == "production_year":
            difference = abs(int(a) - int(b))
            score = max(0.0, 1.0 - difference / 40.0)

        else:
            score = float(
                str(a).strip().casefold()
                == str(b).strip().casefold()
            )

        total += weight * score

        if score == 1.0:
            matched.append(feature)
        else:
            differences.append(feature)

    return (
        total / sum(WEIGHTS.values()),
        matched,
        differences,
    )


def recommend_watches(query, candidates, limit=5):
    """
    GMM所属確率と属性一致度で時計を順位付けする。

    完全な特徴量を持つ商品だけを対象とする。
    合成データ学習モデルによる実験的な推薦。
    """

    missing = [
        key for key in FEATURES
        if query.get(key) is None
        or query.get(key) == ""
    ]

    if missing:
        raise ValueError(
            f"検索条件が不足しています: {missing}"
        )

    valid = [
        item for item in candidates
        if all(
            item.get(key) is not None
            and item.get(key) != ""
            for key in FEATURES
        )
    ]

    if not valid:
        return []

    bundle = load_model()

    rows = [
        {key: item[key] for key in FEATURES}
        for item in [query, *valid]
    ]

    frame = pd.DataFrame(rows, columns=FEATURES)

    encoded = bundle["preprocessor"].transform(frame)
    reduced = bundle["pca"].transform(encoded)

    probabilities = bundle["gmm"].predict_proba(
        reduced
    )

    query_probs = probabilities[0]
    results = []

    for index, item in enumerate(valid):
        candidate_probs = probabilities[index + 1]

        # 所属確率分布の近さ（0〜1）
        gmm_similarity = float(
            np.sqrt(
                query_probs * candidate_probs
            ).sum()
        )
        gmm_similarity = float(
            np.clip(gmm_similarity, 0.0, 1.0)
        )

        attribute_score, matched, differences = (
            attribute_similarity(query, item)
        )

        score = (
            0.7 * attribute_score
            + 0.3 * gmm_similarity
        )

        results.append({
            "watch_id": item["id"],
            "brand": item["brand"],
            "model": item["model"],
            "reference": item["reference"],
            "price_yen": item["price_yen"],
            "is_demo": item.get("is_demo", False),
            "similarity_score": round(score * 100, 1),
            "gmm_similarity": round(
                gmm_similarity, 4
            ),
            "matched_features": matched,
            "different_features": differences,
        })

    results.sort(
        key=lambda item: (
            -item["similarity_score"],
            item["watch_id"],
        )
    )

    return results[:limit]
