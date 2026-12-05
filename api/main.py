
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

app = FastAPI(
    title="VERITIME API",
    version="0.2.0"
)

# CORS設定
app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "https://veritime-frontend.vercel.app",
        "http://localhost:5173",
        "http://localhost:5174",
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# 時計のデータモデル
class Watch(BaseModel):
    id: int
    brand: str
    model: str
    reference: str
    price_yen: int
    condition: str
    verification_status: str


# 動作確認用の仮データ
watches = [
    Watch(
        id=1,
        brand="ROLEX",
        model="Submariner Date",
        reference="126610LN",
        price_yen=1800000,
        condition="中古・良好",
        verification_status="審査済み"
    ),
    Watch(
        id=2,
        brand="OMEGA",
        model="Speedmaster Moonwatch",
        reference="310.30.42.50.01.001",
        price_yen=850000,
        condition="中古・美品",
        verification_status="審査中"
    ),
    Watch(
        id=3,
        brand="CARTIER",
        model="Santos de Cartier",
        reference="WSSA0018",
        price_yen=900000,
        condition="中古・良好",
        verification_status="未審査"
    )
]


# 接続確認用API
@app.get("/hello")
def hello():
    return {"message": "Hello from VERITIME!"}


# 商品一覧取得API
@app.get("/watches", response_model=list[Watch])
def get_watches():
    return watches


# 商品詳細取得API
@app.get("/watches/{watch_id}", response_model=Watch)
def get_watch(watch_id: int):
    for watch in watches:
        if watch.id == watch_id:
            return watch

    raise HTTPException(
        status_code=404,
        detail="時計が見つかりません"
    )
