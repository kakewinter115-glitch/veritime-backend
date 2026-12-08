FROM python:3.14-slim

RUN apt-get update && apt-get install -y --no-install-recommends libgomp1 && rm -rf /var/lib/apt/lists/*

WORKDIR /app

ENV PYTHONDONTWRITEBYTECODE=1
ENV PYTHONUNBUFFERED=1

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY api ./api
COPY ml/inference.py ./ml/inference.py
COPY ml/recommender_v2.py ./ml/recommender_v2.py
COPY ml/price_predictor.py ./ml/price_predictor.py
COPY ml/models/xgboost_price_model_v2.joblib ./ml/models/xgboost_price_model_v2.joblib
COPY ml/models/gmm_watch_similarity_model.joblib ./ml/models/gmm_watch_similarity_model.joblib
COPY ml/models/gmm_watch_recommender_v2.joblib ./ml/models/gmm_watch_recommender_v2.joblib

RUN useradd --create-home appuser
USER appuser

EXPOSE 8080

CMD ["sh", "-c", "exec uvicorn api.main:app --host 0.0.0.0 --port ${PORT:-8080}"]
