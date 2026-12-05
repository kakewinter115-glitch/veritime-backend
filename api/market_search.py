import os
import re
import unicodedata
from datetime import datetime, timezone
from decimal import Decimal, ROUND_HALF_UP
from statistics import median

import httpx

from api.yahoo_throttle import yahoo_get
from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel


from api.local_rate_limit import limit_market_search

router = APIRouter(
    prefix="/market",
    tags=["Market Search"],
)

YAHOO_URL = (
    "https://shopping.yahooapis.jp/"
    "ShoppingWebService/V3/itemSearch"
)

BRAND_ALIASES = {
    "ROLEX": ["ROLEX", "ロレックス"],
    "OMEGA": ["OMEGA", "オメガ"],
    "CARTIER": ["CARTIER", "カルティエ"],
    "GRAND SEIKO": ["GRAND SEIKO", "グランドセイコー"],
    "PATEK PHILIPPE": [
        "PATEK PHILIPPE", "パテックフィリップ"
    ],
    "AUDEMARS PIGUET": [
        "AUDEMARS PIGUET", "オーデマピゲ"
    ],
}

EXCLUDED_WORDS = [
    "ベルト", "バンド", "ストラップ",
    "空箱", "箱のみ", "ケースのみ",
    "パーツ", "互換", "レプリカ",
    "オマージュ", "保護フィルム",
    "買取", "ジャンク", "未使用", "新古品", "未開封",
]


def normalize(value: str) -> str:
    return unicodedata.normalize(
        "NFKC", value
    ).upper()


def matches_watch(
    title: str,
    brand: str,
    reference: str,
) -> bool:
    title = normalize(title)
    brand = normalize(brand).strip()
    reference = normalize(reference).strip()

    # 型番の部分一致による誤検出を避ける
    pattern = (
        r"(?<![A-Z0-9])"
        + re.escape(reference)
        + r"(?![A-Z0-9])"
    )

    if not re.search(pattern, title):
        return False

    aliases = BRAND_ALIASES.get(
        brand, [brand]
    )

    if not any(
        normalize(alias) in title
        for alias in aliases
    ):
        return False

    if any(
        word in title
        for word in EXCLUDED_WORDS
    ):
        return False

    return True


class MarketListing(BaseModel):
    title: str
    price_yen: int
    seller: str
    source: str
    url: str
    condition: str


class MarketSearchResult(BaseModel):
    brand: str
    reference: str
    keyword: str | None
    collected_at: str
    sample_count: int
    sufficient_samples: bool
    min_price_yen: int | None
    max_price_yen: int | None
    avg_price_yen: int | None
    median_price_yen: int | None
    listings: list[MarketListing]
    message: str


@router.get(
    "/search",
    response_model=MarketSearchResult,
    dependencies=[Depends(limit_market_search)],
)
def search_market(
    brand: str = Query(min_length=2, max_length=60),
    reference: str = Query(min_length=4, max_length=60),
    keyword: str | None = Query(default=None, max_length=40),
):
    client_id = os.getenv("YAHOO_CLIENT_ID")

    if not client_id:
        raise HTTPException(
            status_code=503,
            detail="Yahoo! APIのClient IDが未設定です",
        )

    try:
        with httpx.Client(timeout=15.0) as client:
            response = yahoo_get(
                client,
                YAHOO_URL,
                params={
                    "appid": client_id,
                    "query": reference,
                    "condition": "used",
                    "in_stock": "true",
                    "results": 50,
                },
            )
            response.raise_for_status()
            payload = response.json()

    except (httpx.HTTPError, ValueError):
        raise HTTPException(
            status_code=502,
            detail="商品検索APIから情報を取得できません",
        ) from None

    listings = []
    seen_urls = set()

    for item in payload.get("hits", []):
        title = str(item.get("name") or "")
        url = str(item.get("url") or "")

        if not matches_watch(
            title, brand, reference
        ):
            continue

        if keyword and normalize(keyword) not in normalize(title):
            continue

        if not url.startswith("https://"):
            continue

        if url in seen_urls:
            continue

        try:
            price = int(item.get("price"))
        except (TypeError, ValueError):
            continue

        if price <= 0:
            continue

        seen_urls.add(url)

        seller = item.get("seller") or {}

        listings.append(
            MarketListing(
                title=title,
                price_yen=price,
                seller=str(
                    seller.get("name") or "販売店不明"
                ),
                source="Yahoo!ショッピング",
                url=url,
                condition="中古",
            )
        )

    listings.sort(key=lambda x: x.price_yen)

    prices = [
        item.price_yen
        for item in listings
    ]

    count = len(prices)
    sufficient = count >= 3

    if sufficient:
        average = int(
            (
                Decimal(sum(prices))
                / Decimal(count)
            ).quantize(
                Decimal("1"),
                rounding=ROUND_HALF_UP,
            )
        )

        median_price = int(
            Decimal(str(median(prices))).quantize(
                Decimal("1"),
                rounding=ROUND_HALF_UP,
            )
        )
    else:
        average = None
        median_price = None

    return MarketSearchResult(
        brand=brand,
        reference=reference,
        keyword=keyword,
        collected_at=datetime.now(
            timezone.utc
        ).isoformat(),
        sample_count=count,
        sufficient_samples=sufficient,
        min_price_yen=min(prices) if sufficient else None,
        max_price_yen=max(prices) if sufficient else None,
        avg_price_yen=average,
        median_price_yen=median_price,
        listings=listings,
        message=(
            "Yahoo!ショッピングの中古販売提示価格です。"
            "取得した最大50件の検索結果から"
            "型番・ブランドが一致する候補を抽出しました。"
            "商品仕様や真贋の完全確認は未実施です。"
            "市場全体の相場を保証しません。"
        ),
    )
