"""Serve the landing locally and store waitlist stubs in CSV.

This is a hypothesis-collection stub, not a payment backend.

Run from the project root:

    python scripts/waitlist_server.py

Then open http://127.0.0.1:8080/
"""

from __future__ import annotations

import csv
import json
import os
from datetime import datetime, timezone
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs

MAX_BODY = 65_536

PROJECT_DIR = Path(__file__).resolve().parent.parent
WEB_DIR = PROJECT_DIR / "web"
WAITLIST_DIR = PROJECT_DIR / "data" / "waitlist"
SIGNUPS_PATH = WAITLIST_DIR / "signups.csv"
FIELDS = [
    "created_at",
    "email",
    "telegram",
    "follow",
    "team",
    "job",
    "source",
]


def _ensure_csv() -> None:
    WAITLIST_DIR.mkdir(parents=True, exist_ok=True)
    if SIGNUPS_PATH.exists():
        return
    with SIGNUPS_PATH.open("w", encoding="utf-8", newline="") as handle:
        csv.DictWriter(handle, fieldnames=FIELDS).writeheader()


def _as_text(value) -> str:
    if isinstance(value, list):
        return "; ".join(str(item).strip() for item in value if str(item).strip())
    return str(value or "").strip()


def _row_from_payload(payload: dict) -> dict[str, str]:
    return {
        "created_at": _as_text(payload.get("created_at"))
        or datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "email": _as_text(payload.get("email")),
        "telegram": _as_text(payload.get("telegram")),
        "follow": _as_text(payload.get("follow")),
        "team": _as_text(payload.get("team")),
        "job": _as_text(payload.get("job")),
        "source": _as_text(payload.get("source")) or "landing",
    }


def _consent_ok(payload: dict) -> bool:
    value = payload.get("consent")
    if isinstance(value, list):
        value = value[-1] if value else ""
    return str(value).strip().lower() in {"1", "true", "yes", "on"}


class WaitlistHandler(SimpleHTTPRequestHandler):
    def __init__(self, *args, **kwargs) -> None:
        super().__init__(*args, directory=str(WEB_DIR), **kwargs)

    def do_POST(self) -> None:  # noqa: N802
        if self.path.rstrip("/") != "/api/waitlist":
            self.send_error(404)
            return

        try:
            length = int(self.headers.get("Content-Length", "0"))
        except ValueError:
            self._json(400, {"ok": False, "error": "bad_length"})
            return
        if length > MAX_BODY:
            self._json(413, {"ok": False, "error": "too_large"})
            return
        raw = self.rfile.read(length) if length else b"{}"
        content_type = self.headers.get("Content-Type", "")

        if "application/json" in content_type:
            payload = json.loads(raw.decode("utf-8") or "{}")
        else:
            parsed = parse_qs(raw.decode("utf-8"), keep_blank_values=True)
            payload = {
                key: values if len(values) > 1 else (values[-1] if values else "")
                for key, values in parsed.items()
            }

        if not _consent_ok(payload):
            self._json(400, {"ok": False, "error": "consent_required"})
            return

        row = _row_from_payload(payload)
        if not row["email"]:
            self._json(400, {"ok": False, "error": "email_required"})
            return
        if not row["follow"] or not row["job"]:
            self._json(400, {"ok": False, "error": "survey_required"})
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
    host = os.environ.get("WAITLIST_HOST", "127.0.0.1")
    port = int(os.environ.get("WAITLIST_PORT", "8080"))
    _ensure_csv()
    server = ThreadingHTTPServer((host, port), WaitlistHandler)
    print(f"Landing: http://{host}:{port}/", flush=True)
    print(f"Waitlist CSV: {SIGNUPS_PATH}", flush=True)
    server.serve_forever()


if __name__ == "__main__":
    main()
