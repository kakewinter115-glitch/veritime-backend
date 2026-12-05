from collections import defaultdict, deque
from threading import Lock
from time import monotonic

from fastapi import HTTPException, Request


WINDOW_SECONDS = 60

# ローカル開発用・プロセス内の利用履歴
_history: dict[
    tuple[str, str], deque[float]
] = defaultdict(deque)

_lock = Lock()


def check_limit(
    request: Request,
    category: str,
    max_requests: int,
) -> None:
    client_ip = (
        request.client.host
        if request.client
        else "unknown"
    )

    key = (category, client_ip)
    now = monotonic()

    with _lock:
        history = _history[key]

        # 60秒以上前の履歴を削除
        while history and now - history[0] >= WINDOW_SECONDS:
            history.popleft()

        if len(history) >= max_requests:
            remaining = max(
                1,
                int(WINDOW_SECONDS - (now - history[0])),
            )

            raise HTTPException(
                status_code=429,
                detail=(
                    "APIの利用回数が上限に達しました。"
                    f"約{remaining}秒後に再試行してください。"
                ),
            )

        history.append(now)


def limit_market_search(request: Request) -> None:
    check_limit(
        request,
        category="market_search",
        max_requests=20,
    )


def limit_market_ai(request: Request) -> None:
    check_limit(
        request,
        category="market_ai",
        max_requests=4,
    )
