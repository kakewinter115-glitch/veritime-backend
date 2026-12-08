import json
from pathlib import Path

import joblib
import numpy as np
import pandas as pd

from sklearn.compose import ColumnTransformer
from sklearn.preprocessing import OneHotEncoder
from sklearn.pipeline import Pipeline
from sklearn.model_selection import train_test_split
from sklearn.metrics import (
    mean_absolute_error,
    mean_squared_error,
    r2_score,
)
from xgboost import XGBRegressor


SEED = 42
N_SAMPLES = 10000
rng = np.random.default_rng(SEED)

# Synthetic demo assumptions, not real market prices.
CATALOG = [
    {
        "brand": "ROLEX",
        "model": "Submariner Date",
        "reference": "126610LN",
        "dial": "Black",
        "base_price": 1800000,
    },
    {
        "brand": "OMEGA",
        "model": "Speedmaster Moonwatch",
        "reference": "310.30.42.50.01.001",
        "dial": "Black",
        "base_price": 850000,
    },
    {
        "brand": "CARTIER",
        "model": "Santos de Cartier",
        "reference": "WSSA0018",
        "dial": "White",
        "base_price": 900000,
    },
]

CONDITION_FACTORS = {
    "新品・未使用": 1.15,
    "中古・美品": 1.05,
    "中古・良好": 1.00,
    "中古・使用感あり": 0.85,
}

ACCESSORY_FACTORS = {
    "箱・保証書あり": 1.00,
    "箱のみ": 0.95,
    "付属品なし": 0.90,
}

FEATURES = [
    "brand",
    "model",
    "reference",
    "condition",
    "dial",
    "accessories",
]


def generate_dataset():
    records = []

    for _ in range(N_SAMPLES):
        item = CATALOG[rng.integers(len(CATALOG))]

        condition = str(
            rng.choice(list(CONDITION_FACTORS))
        )
        accessories = str(
            rng.choice(list(ACCESSORY_FACTORS))
        )

        noise = rng.lognormal(
            mean=0,
            sigma=0.04,
        )

        price = (
            item["base_price"]
            * CONDITION_FACTORS[condition]
            * ACCESSORY_FACTORS[accessories]
            * noise
        )

        records.append({
            "brand": item["brand"],
            "model": item["model"],
            "reference": item["reference"],
            "condition": condition,
            "dial": item["dial"],
            "accessories": accessories,
            "price_yen": round(price),
        })

    return pd.DataFrame(records)


def evaluate(actual, predicted):
    return {
        "mae_yen": round(
            float(mean_absolute_error(actual, predicted)), 2
        ),
        "rmse_yen": round(
            float(np.sqrt(
                mean_squared_error(actual, predicted)
            )), 2
        ),
        "r2": round(
            float(r2_score(actual, predicted)), 6
        ),
    }


def main():
    df = generate_dataset()

    X = df[FEATURES]
    y = df["price_yen"]

    X_train, X_test, y_train, y_test = train_test_split(
        X,
        y,
        test_size=0.2,
        random_state=SEED,
        stratify=df["reference"],
    )

    preprocessor = ColumnTransformer([
        (
            "categorical",
            OneHotEncoder(
                handle_unknown="error",
                sparse_output=False,
            ),
            FEATURES,
        ),
    ])

    model = Pipeline([
        ("preprocessor", preprocessor),
        ("regressor", XGBRegressor(
            objective="reg:squarederror",
            n_estimators=500,
            max_depth=4,
            learning_rate=0.03,
            subsample=0.9,
            colsample_bytree=0.9,
            random_state=SEED,
            tree_method="hist",
            n_jobs=2,
        )),
    ])

    model.fit(X_train, y_train)

    predictions = model.predict(X_test)

    # Baseline: median price for each reference.
    reference_medians = (
        X_train.assign(price_yen=y_train)
        .groupby("reference")["price_yen"]
        .median()
    )

    baseline_predictions = (
        X_test["reference"]
        .map(reference_medians)
    )

    metrics = {
        "dataset_type": "synthetic",
        "random_seed": SEED,
        "total_samples": len(df),
        "train_samples": len(X_train),
        "test_samples": len(X_test),
        "baseline": evaluate(
            y_test, baseline_predictions
        ),
        "xgboost": evaluate(
            y_test, predictions
        ),
    }

    print("===== Evaluation =====")
    print(json.dumps(
        metrics,
        ensure_ascii=False,
        indent=2,
    ))

    supported_products = [
        {
            key: item[key]
            for key in (
                "brand",
                "model",
                "reference",
                "dial",
            )
        }
        for item in CATALOG
    ]

    artifact = {
        "model": model,
        "model_version": "xgboost-v2",
        "is_synthetic": True,
        "features": FEATURES,
        "supported_products": supported_products,
        "conditions": list(CONDITION_FACTORS),
        "accessories": list(ACCESSORY_FACTORS),
        "metrics": metrics,
    }

    output_dir = (
        Path(__file__).resolve().parents[1]
        / "models"
    )

    output_dir.mkdir(
        parents=True,
        exist_ok=True,
    )

    model_path = (
        output_dir
        / "xgboost_price_model_v2.joblib"
    )

    joblib.dump(
        artifact,
        model_path,
        compress=3,
    )

    metrics_path = (
        output_dir
        / "xgboost_v2_metrics.json"
    )

    metrics_path.write_text(
        json.dumps(
            metrics,
            ensure_ascii=False,
            indent=2,
        ),
        encoding="utf-8",
    )

    print("\n===== Model saved =====")
    print(model_path)

    print("\n===== Prediction test =====")

    sample = pd.DataFrame([{
        "brand": "ROLEX",
        "model": "Submariner Date",
        "reference": "126610LN",
        "condition": "中古・良好",
        "dial": "Black",
        "accessories": "箱・保証書あり",
    }])

    prediction = model.predict(sample)[0]

    print(f"Predicted price: {prediction:,.0f} yen")
    print("Synthetic model: True")


if __name__ == "__main__":
    main()
