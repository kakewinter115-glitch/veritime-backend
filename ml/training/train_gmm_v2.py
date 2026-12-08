from pathlib import Path

import joblib
import numpy as np
import pandas as pd

from sklearn.compose import ColumnTransformer
from sklearn.decomposition import PCA
from sklearn.mixture import GaussianMixture
from sklearn.preprocessing import OneHotEncoder, StandardScaler


# GMM V2で使用する9特徴量
FEATURES = [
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

CATEGORICAL = [
    "brand",
    "condition",
    "dial",
    "case_material",
    "strap_material",
    "movement",
    "accessories",
]

NUMERIC = ["case_size_mm", "production_year"]

RNG = np.random.default_rng(42)

# 合成データ生成用の時計タイプ
# 実際の商品の仕様を表すものではない
PROFILES = [
    {
        "brands": ["ROLEX", "OMEGA", "TUDOR"],
        "dials": ["Black", "Blue", "Green"],
        "cases": ["Stainless Steel", "Titanium"],
        "straps": ["Stainless Steel", "Rubber"],
        "movements": ["Automatic"],
        "size": 41,
        "years": (2005, 2026),
    },
    {
        "brands": ["CARTIER", "ROLEX", "GRAND SEIKO"],
        "dials": ["White", "Silver", "Black"],
        "cases": ["Stainless Steel", "Yellow Gold", "Rose Gold"],
        "straps": ["Leather", "Stainless Steel"],
        "movements": ["Automatic", "Quartz"],
        "size": 36,
        "years": (1995, 2026),
    },
    {
        "brands": ["OMEGA", "SEIKO", "CARTIER"],
        "dials": ["White", "Silver", "Black"],
        "cases": ["Stainless Steel", "Yellow Gold"],
        "straps": ["Leather", "Stainless Steel"],
        "movements": ["Manual", "Automatic"],
        "size": 35,
        "years": (1965, 2005),
    },
    {
        "brands": ["OMEGA", "SEIKO", "TUDOR"],
        "dials": ["Black", "Blue", "Green"],
        "cases": ["Titanium", "Ceramic", "Stainless Steel"],
        "straps": ["Rubber", "Fabric", "Stainless Steel"],
        "movements": ["Automatic", "Quartz"],
        "size": 43,
        "years": (2010, 2026),
    },
]


def pick(values):
    return str(RNG.choice(values))


def generate_training_data(n=1200):
    records = []

    for _ in range(n):
        profile = PROFILES[int(RNG.integers(len(PROFILES)))]

        year = int(RNG.integers(
            profile["years"][0],
            profile["years"][1] + 1,
        ))

        size = round(
            float(np.clip(
                RNG.normal(profile["size"], 1.8),
                25,
                50,
            )),
            1,
        )

        condition = pick([
            "新品・未使用",
            "中古・美品",
            "中古・良好",
            "中古・使用感あり",
        ])

        accessories = pick([
            "箱・保証書あり",
            "箱のみ",
            "付属品なし",
        ])

        records.append({
            "brand": pick(profile["brands"]),
            "condition": condition,
            "dial": pick(profile["dials"]),
            "case_material": pick(profile["cases"]),
            "case_size_mm": size,
            "strap_material": pick(profile["straps"]),
            "movement": pick(profile["movements"]),
            "accessories": accessories,
            "production_year": year,
        })

    return pd.DataFrame(records, columns=FEATURES)


def train():
    print("GMM V2の学習を開始")

    # 1. デモ用合成データ
    data = generate_training_data()
    print("学習データ:", len(data), "件")

    # 2. カテゴリを数値化・数値特徴を標準化
    preprocessor = ColumnTransformer([
        (
            "categorical",
            OneHotEncoder(
                handle_unknown="ignore",
                sparse_output=False,
            ),
            CATEGORICAL,
        ),
        (
            "numeric",
            StandardScaler(),
            NUMERIC,
        ),
    ])

    encoded = preprocessor.fit_transform(data)

    # 3. PCAによる次元削減
    pca = PCA(n_components=8, random_state=42)
    reduced = pca.fit_transform(encoded)

    # 4. GMMのクラスタ数をBICで選択
    candidates = []

    for k in range(2, 7):
        gmm = GaussianMixture(
            n_components=k,
            covariance_type="diag",
            reg_covar=0.001,
            random_state=42,
            n_init=2,
            max_iter=200,
        )
        gmm.fit(reduced)
        bic = gmm.bic(reduced)
        print(f"クラスタ数 {k}: BIC = {bic:.2f}")
        candidates.append((bic, gmm))

    _, best_gmm = min(candidates, key=lambda x: x[0])

    # 5. 推薦APIでも使用できるよう一括保存
    bundle = {
        "model_name": "VERITIME GMM V2",
        "model_type": "experimental_gmm",
        "training_data_type": "synthetic",
        "input_features": FEATURES,
        "categorical_features": CATEGORICAL,
        "numeric_features": NUMERIC,
        "preprocessor": preprocessor,
        "pca": pca,
        "gmm": best_gmm,
        "n_components": best_gmm.n_components,
        "training_samples": len(data),
    }

    model_path = (
        Path(__file__).resolve().parents[1]
        / "models"
        / "gmm_watch_recommender_v2.joblib"
    )

    model_path.parent.mkdir(parents=True, exist_ok=True)
    joblib.dump(bundle, model_path, compress=3)

    print("選択クラスタ数:", best_gmm.n_components)
    print("モデル保存先:", model_path)
    print("GMM V2学習完了")
    print("注意: 合成データで学習した実験モデルです")


if __name__ == "__main__":
    train()
