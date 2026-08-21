"""Serve the landing locally and store waitlist stubs in CSV.

This is a hypothesis-collection stub, not a payment backend.

Run from the project root:

    python scripts/waitlist_server.py

Then open http://127.0.0.1:8080/
"""

from __future__ import annotations

import csv
import json
from datetime import datetime, timezone
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs

PROJECT_DIR = Path(__file__).resolve().parent.parent
WEB_DIR = PROJECT_DIR / "web"
WAITLIST_DIR = PROJECT_DIR / "data" / "waitlist"
SIGNUPS_PATH = WAITLIST_DIR / "signups.csv"
FIELDS = [
    "created_at",
    "email",
    "telegram",
    "team",
    "job",
    "pay_signal",
    "consent",
    "source",
]


def _ensure_csv() -> None:
    WAITLIST_DIR.mkdir(parents=True, exist_ok=True)
    if SIGNUPS_PATH.exists():
        return
    with SIGNUPS_PATH.open("w", encoding="utf-8", newline="") as handle:
        csv.DictWriter(handle, fieldnames=FIELDS).writeheader()


def _row_from_payload(payload: dict[str, str]) -> dict[str, str]:
    return {
        "created_at": payload.get("created_at")
        or datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "email": payload.get("email", "").strip(),
        "telegram": payload.get("telegram", "").strip(),
        "team": payload.get("team", "").strip(),
        "job": payload.get("job", "").strip(),
        "pay_signal": payload.get("pay_signal", "").strip(),
        "consent": payload.get("consent", "").strip(),
        "source": payload.get("source", "landing").strip() or "landing",
    }


class WaitlistHandler(SimpleHTTPRequestHandler):
    def __init__(self, *args, **kwargs) -> None:
        super().__init__(*args, directory=str(WEB_DIR), **kwargs)

    def do_POST(self) -> None:  # noqa: N802
        if self.path.rstrip("/") != "/api/waitlist":
            self.send_error(404)
            return

        length = int(self.headers.get("Content-Length", "0"))
        raw = self.rfile.read(length)
        content_type = self.headers.get("Content-Type", "")

        if "application/json" in content_type:
            payload = json.loads(raw.decode("utf-8") or "{}")
        else:
            parsed = parse_qs(raw.decode("utf-8"), keep_blank_values=True)
            payload = {key: values[-1] if values else "" for key, values in parsed.items()}

        row = _row_from_payload(payload)
        if not row["email"]:
            self._json(400, {"ok": False, "error": "email_required"})
            return

        _ensure_csv()
        with SIGNUPS_PATH.open("a", encoding="utf-8", newline="") as handle:
            csv.DictWriter(handle, fieldnames=FIELDS).writerow(row)

        if "application/json" in content_type:
            self._json(200, {"ok": True})
            return

        self.send_response(303)
        self.send_header("Location", "/thanks.html")
        self.end_headers()

    def _json(self, status: int, body: dict) -> None:
        encoded = json.dumps(body).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(encoded)))
        self.end_headers()
        self.wfile.write(encoded)

    def log_message(self, format: str, *args) -> None:  # noqa: A003
        super().log_message(format, *args)


def main() -> None:
    _ensure_csv()
    server = ThreadingHTTPServer(("127.0.0.1", 8080), WaitlistHandler)
    print("Landing: http://127.0.0.1:8080/", flush=True)
    print(f"Waitlist CSV: {SIGNUPS_PATH}", flush=True)
    server.serve_forever()


if __name__ == "__main__":
    main()
