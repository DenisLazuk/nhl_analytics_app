"""Submit canonical URLs to IndexNow (Bing, Yandex, Seznam, Naver). Run after deploy."""

from __future__ import annotations

import json
import sys
import urllib.error
import urllib.request

INDEXNOW_KEY = "a7f3e9c2b84d6015"
HOST = "hockeynumbers.app"
KEY_URL = f"https://{HOST}/{INDEXNOW_KEY}.txt"
URLS = [
    f"https://{HOST}/",
    f"https://{HOST}/model.html",
    f"https://{HOST}/llms.txt",
]
ENDPOINT = "https://api.indexnow.org/indexnow"
# Cloudflare blocks default Python-urllib User-Agent (403 on key file).
REQUEST_HEADERS = {
    "User-Agent": "hockeynumbers-indexnow/1.0 (+https://hockeynumbers.app/)",
}


def _open(url: str, *, data: bytes | None = None, method: str = "GET") -> object:
    req = urllib.request.Request(url, data=data, headers=REQUEST_HEADERS, method=method)
    return urllib.request.urlopen(req, timeout=30)


def _verify_key_on_prod() -> None:
    try:
        with _open(KEY_URL) as resp:
            body = resp.read().decode("utf-8").strip()
    except urllib.error.HTTPError as exc:
        print(
            f"Key file not on prod: {KEY_URL} → HTTP {exc.code}. "
            'Deploy web/ first: bash "/c/Users/denis/Software/NHL Analytics App/deploy/publish-web.sh"',
            file=sys.stderr,
        )
        raise SystemExit(1) from exc
    if body != INDEXNOW_KEY:
        print(
            f"Key file mismatch at {KEY_URL}: expected {INDEXNOW_KEY!r}, got {body!r}",
            file=sys.stderr,
        )
        raise SystemExit(1)


def main() -> int:
    _verify_key_on_prod()
    payload = {
        "host": HOST,
        "key": INDEXNOW_KEY,
        "keyLocation": f"https://{HOST}/{INDEXNOW_KEY}.txt",
        "urlList": URLS,
    }
    req = urllib.request.Request(
        ENDPOINT,
        data=json.dumps(payload).encode("utf-8"),
        headers={
            **REQUEST_HEADERS,
            "Content-Type": "application/json; charset=utf-8",
        },
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=30) as resp:
            print(f"IndexNow: HTTP {resp.status}")
            print("URLs:", ", ".join(URLS))
    except urllib.error.HTTPError as exc:
        body = exc.read().decode("utf-8", errors="replace")
        print(f"IndexNow: HTTP {exc.code} — {body}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
