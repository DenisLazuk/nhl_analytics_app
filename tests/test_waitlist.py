from waitlist_server import _as_text, _consent_ok, _row_from_payload


def test_as_text_joins_lists():
    assert _as_text(["telegram", "stats"]) == "telegram; stats"
    assert _as_text("  TOR  ") == "TOR"
    assert _as_text(None) == ""


def test_consent_ok():
    assert _consent_ok({"consent": "1"})
    assert _consent_ok({"consent": ["0", "on"]})
    assert not _consent_ok({})
    assert not _consent_ok({"consent": "no"})


def test_row_from_payload_joins_survey():
    row = _row_from_payload(
        {
            "email": "a@b.c",
            "telegram": "@t",
            "follow": ["telegram", "stats"],
            "job": ["morning"],
            "team": "TOR",
            "consent": "1",
        }
    )
    assert row["email"] == "a@b.c"
    assert row["follow"] == "telegram; stats"
    assert row["job"] == "morning"
    assert row["source"] == "landing"
