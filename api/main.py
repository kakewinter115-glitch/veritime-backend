
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

app = FastAPI(
    title="VERITIME API",
    version="0.1.0"
)

# ReactからFastAPIへの通信を許可する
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

@app.get("/hello")
def hello():
    return {"message": "Hello from VERITIME!"}
