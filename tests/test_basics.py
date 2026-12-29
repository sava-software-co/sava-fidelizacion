from __future__ import annotations

from datetime import UTC, datetime, timedelta, timezone

import pytest

from sava_loyalty.auth import AttemptLimiter, session_is_valid, verify_pin
from sava_loyalty.card import stamp_card_html
from sava_loyalty.clock import (
    bogota_date,
    ensure_aware,
    format_bogota,
    from_iso,
    system_clock,
    to_bogota,
    to_iso,
)
from sava_loyalty.config import AppConfig, ConfigError
from sava_loyalty.money import format_cop
from sava_loyalty.phone import InvalidPhoneError, format_phone, mask_phone, normalize_phone
from sava_loyalty.sanitize import clean_text, csv_safe, is_http_url, is_payment_url
from tests.conftest import FrozenClock


# ------------------------------------------------------------------ phone
@pytest.mark.parametrize(
    "raw",
    [
        "3001234567",
        "+573001234567",
        "300 123 4567",
        "573001234567",
        "(300) 123-4567",
        "0057 300 1234567",
    ],
)
def test_phone_valid_formats_normalize(raw: str) -> None:
    assert normalize_phone(raw) == "+573001234567"


@pytest.mark.parametrize(
    "raw",
    [
        "6012345678",
        "2345678",
        "+14155550123",
        "300123456",
        "30012345678",
        "abc",
        "",
        "+57 601 234 5678",
    ],
)
def test_phone_invalid_formats_rejected(raw: str) -> None:
    with pytest.raises(InvalidPhoneError):
        normalize_phone(raw)


def test_phone_non_string_rejected() -> None:
    with pytest.raises(InvalidPhoneError):
        normalize_phone(3001234567)  # type: ignore[arg-type]


def test_phone_display_helpers() -> None:
    assert format_phone("+573001234567") == "300 123 4567"
    assert mask_phone("+573001234567") == "300 *** 4567"


# ------------------------------------------------------------------ money
@pytest.mark.parametrize(
    ("amount", "text"),
    [(0, "$0"), (999, "$999"), (50_000, "$50.000"), (1_234_567, "$1.234.567"), (-1500, "-$1.500")],
)
def test_format_cop(amount: int, text: str) -> None:
    assert format_cop(amount) == text


@pytest.mark.parametrize("bad", [50.0, True, "50000"])
def test_format_cop_rejects_non_int(bad: object) -> None:
    with pytest.raises(TypeError):
        format_cop(bad)  # type: ignore[arg-type]


# ------------------------------------------------------------------ clock
def test_clock_roundtrip_and_bogota_day_cut() -> None:
    # 2026-12-02 03:00 UTC is still 2026-12-01 22:00 in Bogota (UTC-5, no DST).
    moment = datetime(2026, 12, 2, 3, 0, tzinfo=UTC)
    assert bogota_date(moment).isoformat() == "2026-12-01"
    assert to_bogota(moment).hour == 22
    assert from_iso(to_iso(moment)) == moment
    assert to_iso(moment.astimezone(timezone(timedelta(hours=-5)))).endswith("+00:00")


def test_clock_rejects_naive_datetimes() -> None:
    with pytest.raises(ValueError):
        ensure_aware(datetime(2026, 1, 1))
    with pytest.raises(ValueError):
        from_iso("2026-01-01T10:00:00")


def test_system_clock_is_aware_and_format() -> None:
    assert system_clock().tzinfo is not None
    assert format_bogota(datetime(2026, 12, 1, 20, 5, tzinfo=UTC)) == "01/12/2026 3:05 p. m."
    assert format_bogota(datetime(2026, 12, 1, 15, 0, tzinfo=UTC)) == "01/12/2026 10:00 a. m."


# ------------------------------------------------------------------ sanitize
def test_clean_text_and_csv_safe() -> None:
    assert clean_text("  Ana \n\t  María\x00 ") == "Ana María"
    assert len(clean_text("x" * 500, max_len=10)) == 10
    assert csv_safe("=1+1") == "'=1+1"
    assert csv_safe("@cmd") == "'@cmd"
    assert csv_safe("Ana") == "Ana"
    assert csv_safe(5) == 5
    with pytest.raises(TypeError):
        clean_text(5)  # type: ignore[arg-type]


def test_is_http_url() -> None:
    assert is_http_url("https://pay.example.com/x?a=1")
    assert not is_http_url("javascript:alert(1)")
    assert not is_http_url("https://a b.com")


# ------------------------------------------------------------------ auth
def test_verify_pin() -> None:
    assert verify_pin("1234", "1234")
    assert not verify_pin("1235", "1234")
    assert not verify_pin("", "")
    assert not verify_pin(1234, "1234")  # type: ignore[arg-type]


def test_session_timeout() -> None:
    t0 = datetime(2026, 12, 1, 15, 0, tzinfo=UTC)
    assert session_is_valid(t0, t0 + timedelta(hours=7, minutes=59), 8)
    assert not session_is_valid(t0, t0 + timedelta(hours=8), 8)
    assert not session_is_valid(None, t0, 8)


def test_attempt_limiter_blocks_and_expires() -> None:
    clock = FrozenClock()
    limiter = AttemptLimiter(clock, max_attempts=3, window_seconds=60)
    for _ in range(3):
        assert not limiter.is_blocked("staff")
        limiter.record_failure("staff")
    assert limiter.is_blocked("staff")
    assert not limiter.is_blocked("admin")
    clock.advance(seconds=61)
    assert not limiter.is_blocked("staff")
    limiter.record_failure("staff")
    limiter.reset("staff")
    assert not limiter.is_blocked("staff")


# ------------------------------------------------------------------ config
GOOD = {"staff_pin": "1111", "admin_pin": "2222", "code_pepper": "p"}


def test_config_defaults_and_flags() -> None:
    # An old ``session_hours`` secret is ignored: staff sessions always last STAFF_SESSION_HOURS.
    cfg = AppConfig.from_mapping({**GOOD, "nfc_enabled": True, "session_hours": 4})
    assert cfg.storage_backend == "excel"
    assert cfg.nfc_enabled is True
    assert not hasattr(cfg, "session_hours")


@pytest.mark.parametrize(
    "secrets",
    [
        {"admin_pin": "2", "code_pepper": "p"},
        {**GOOD, "admin_pin": "1111"},
        {**GOOD, "storage_backend": "mongo"},
        {**GOOD, "storage_backend": "gsheets"},
    ],
)
def test_config_errors(secrets: dict) -> None:
    with pytest.raises(ConfigError):
        AppConfig.from_mapping(secrets)


@pytest.mark.parametrize(
    ("value", "expected"), [("", ""), ("2222", ""), ("1111", ""), (" 9999 ", "9999")]
)
def test_master_pin_never_falls_back_to_a_shared_pin(value: str, expected: str) -> None:
    assert AppConfig.from_mapping({**GOOD, "sava_master_pin": value}).master_pin == expected


@pytest.mark.parametrize(
    "url",
    [
        "",
        "http://savasoftware.streamlit.app/~/+/app/static/pagar.html",
        "https://savasoftware.streamlit.app.evil.co/pagar.html",
        "https://savasoftware.streamlit.app@evil.co/pagar.html",
        "https://evil.co\\@savasoftware.streamlit.app/pagar.html",
        "https://savasoftware.streamlit.app:8443/pagar.html",
        "https://pagos-falsos.co/bre-b",
    ],
)
def test_payment_link_only_to_pages_made_by_sava(url: str) -> None:
    assert not is_payment_url(url)
    assert is_payment_url(
        "https://savasoftware.streamlit.app/~/+/app/static/pagar-aromaimperial.html"
    )


def test_config_accepts_pasted_json_key() -> None:
    key = '{"type": "service_account", "client_email": "bot@x.iam.gserviceaccount.com"}'
    cfg = AppConfig.from_mapping(
        {**GOOD, "storage_backend": "gsheets", "sheet_id": "abc", "gcp_service_account_json": key}
    )
    assert cfg.gcp_service_account["client_email"].startswith("bot@")
    with pytest.raises(ConfigError):
        AppConfig.from_mapping(
            {**GOOD, "storage_backend": "gsheets", "sheet_id": "a", "gcp_service_account_json": "{"}
        )


def test_config_gsheets_ok() -> None:
    cfg = AppConfig.from_mapping(
        {**GOOD, "storage_backend": "gsheets", "sheet_id": "abc", "gcp_service_account": {"k": "v"}}
    )
    assert cfg.storage_backend == "gsheets"


# ------------------------------------------------------------------ card
def test_stamp_card_html_counts_and_escapes() -> None:
    html = stamp_card_html(3, 5, "#2563EB", "<b>Corte</b>")
    assert html.count('class="sava-stamp"') == 5
    assert html.count("✓") == 3
    assert "<b>Corte</b>" not in html
    assert stamp_card_html(99, 5, "#fff", "x").count("✓") == 5


def test_session_limiter_blocks_one_session_not_the_others() -> None:
    from datetime import UTC, datetime, timedelta

    from sava_loyalty.auth import SessionLimiter

    now = [datetime(2026, 12, 18, tzinfo=UTC)]
    guard = SessionLimiter(lambda: now[0], per_session=3, session_window=60, in_total=5)
    for _ in range(3):
        guard.record_failure("staff", "stranger")
    assert guard.is_blocked("staff", "stranger")
    assert not guard.is_blocked("staff", "counter")  # staff can still log in
    guard.record_failure("staff", "other")
    guard.record_failure("staff", "another")
    assert guard.is_blocked("staff", "counter")  # total cap still stops many-session guessing
    guard.reset("staff", "counter")
    assert guard.is_blocked("staff", "counter")  # a success never refunds others' guesses
    now[0] += timedelta(hours=1, seconds=1)
    assert not guard.is_blocked("staff", "stranger") and not guard.is_blocked("staff", "counter")
    with pytest.raises(ValueError):
        SessionLimiter(lambda: now[0], per_session=5, in_total=4)


def test_attempt_limiter_forgets_expired_keys() -> None:
    from datetime import UTC, datetime, timedelta

    now = [datetime(2026, 12, 18, tzinfo=UTC)]
    limiter = AttemptLimiter(lambda: now[0], max_attempts=2, window_seconds=60)
    limiter.record_failure("k")
    now[0] += timedelta(seconds=61)
    assert not limiter.is_blocked("k")
    assert limiter._failures == {}


def test_mask_name_hides_name_and_length() -> None:
    from sava_loyalty.sanitize import mask_name

    assert mask_name("ana maría") == "A•••"
    assert mask_name("Bo") == "B•••"
    assert mask_name("  ") == "•••"
