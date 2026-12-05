from threading import Lock
from time import monotonic, sleep

import httpx


_lock = Lock()
_next_request_at = 0.0

MIN_INTERVAL = 1.1


def yahoo_get(
    client: httpx.Client,
    url: str,
    *,
    params: dict,
) -> httpx.Response:
    global _next_request_at

    with _lock:
        wait = _next_request_at - monotonic()

        if wait > 0:
            sleep(wait)

        _next_request_at = monotonic() + MIN_INTERVAL

        return client.get(url, params=params)
