"""Staff sessions kept across reloads: signed token, 6-hour life, business/profile/PIN binding."""

from __future__ import annotations

import base64
import json
from datetime import UTC, datetime, timedelta

import pytest

from sava_loyalty import staff_session as ss
from sava_loyalty.clock import system_clock
from sava_loyalty.tenants import (
    DEFAULT_SLUG,
    MemoryBlobStore,
    Tenant,
    TenantDirectory,
)

NOW = datetime(2026, 12, 27, 15, 0, tzinfo=UTC)
KEY = ss.signing_key("staff-session", "test-pepper")
FP = ss.credential_fingerprint(KEY, "el-paisa", "staff", "pbkdf2_sha256$1$a$b")


def _verify(token, *, slug="el-paisa", role="staff", fp=FP, now=NOW, revoked=None, key=KEY):
    return ss.verify(token, key, slug=slug, role=role, credential_fp=fp, now=now, revoked=revoked)


def test_six_hours_is_the_rule() -> None:
    assert ss.STAFF_SESSION_HOURS == 6
    assert ss.STAFF_SESSION_SECONDS == 6 * 3600


def test_issue_and_verify_round_trip() -> None:
    session, token = ss.issue(KEY, "el-paisa", "staff", FP, NOW)
    got = _verify(token)
    assert got == session
    assert got.started == NOW
    assert got.expires_at() == int(NOW.timestamp()) + 6 * 3600
    assert len(token) <= ss.MAX_TOKEN_CHARS


def test_token_never_carries_the_pin_or_its_fingerprint() -> None:
    _, token = ss.issue(KEY, "el-paisa", "staff", FP, NOW)
    body = json.loads(base64.urlsafe_b64decode(token.split(".")[0] + "=="))
    assert set(body) == {"v", "n", "r", "t", "x"}
    assert FP not in token and "pbkdf2" not in token


def test_each_login_gets_its_own_nonce() -> None:
    a, _ = ss.issue(KEY, "el-paisa", "staff", FP, NOW)
    b, _ = ss.issue(KEY, "el-paisa", "staff", FP, NOW)
    assert a.nonce != b.nonce


def test_issue_needs_a_pin_fingerprint() -> None:
    with pytest.raises(ValueError):
        ss.issue(KEY, "el-paisa", "staff", "", NOW)


def test_naive_datetimes_are_rejected() -> None:
    with pytest.raises(ValueError):
        ss.issue(KEY, "el-paisa", "staff", FP, datetime(2026, 12, 27, 10, 0))


@pytest.mark.parametrize(
    ("elapsed", "ok"),
    [
        (timedelta(0), True),
        (timedelta(hours=5, minutes=59, seconds=59), True),
        (timedelta(hours=6), False),
        (timedelta(hours=9), False),
    ],
)
def test_expires_after_six_hours(elapsed, ok) -> None:
    _, token = ss.issue(KEY, "el-paisa", "staff", FP, NOW)
    assert (_verify(token, now=NOW + elapsed) is not None) is ok


def test_token_from_the_future_is_rejected() -> None:
    _, token = ss.issue(KEY, "el-paisa", "staff", FP, NOW + timedelta(hours=1))
    assert _verify(token) is None
    _, near = ss.issue(KEY, "el-paisa", "staff", FP, NOW + timedelta(minutes=2))
    assert _verify(near) is not None  # small clock skew is tolerated


def test_tampered_token_is_rejected() -> None:
    _, token = ss.issue(KEY, "el-paisa", "staff", FP, NOW)
    body, sig = token.split(".")
    data = json.loads(base64.urlsafe_b64decode(body + "=="))
    data["r"] = "admin"
    forged = base64.urlsafe_b64encode(json.dumps(data).encode()).rstrip(b"=").decode()
    assert _verify(f"{forged}.{sig}", role="admin") is None
    flipped = sig[:-1] + ("A" if sig[-1] != "A" else "B")
    assert _verify(f"{body}.{flipped}") is None


def test_other_signing_key_is_rejected() -> None:
    _, token = ss.issue(KEY, "el-paisa", "staff", FP, NOW)
    assert _verify(token, key=ss.signing_key("staff-session", "other")) is None


def test_wrong_business_is_rejected() -> None:
    _, token = ss.issue(KEY, "el-paisa", "staff", FP, NOW)
    assert _verify(token, slug="otro-negocio") is None


def test_wrong_business_even_with_matching_fingerprint_is_rejected() -> None:
    other_fp = ss.credential_fingerprint(KEY, "otro-negocio", "staff", "pbkdf2_sha256$1$a$b")
    _, token = ss.issue(KEY, "el-paisa", "staff", other_fp, NOW)
    assert _verify(token, slug="otro-negocio", fp=other_fp) is None


def test_wrong_profile_is_rejected() -> None:
    _, token = ss.issue(KEY, "el-paisa", "staff", FP, NOW)
    assert _verify(token, role="admin") is None


def test_pin_change_invalidates_the_token() -> None:
    _, token = ss.issue(KEY, "el-paisa", "staff", FP, NOW)
    new_fp = ss.credential_fingerprint(KEY, "el-paisa", "staff", "pbkdf2_sha256$1$c$d")
    assert new_fp != FP
    assert _verify(token, fp=new_fp) is None
    assert _verify(token, fp=None) is None  # PIN removed or business turned off


def test_revoked_session_is_rejected_and_forgotten_later() -> None:
    session, token = ss.issue(KEY, "el-paisa", "staff", FP, NOW)
    revoked = ss.RevokedSessions()
    assert _verify(token, revoked=revoked) is not None
    revoked.revoke(session)
    assert revoked.is_revoked(session, NOW)
    assert _verify(token, revoked=revoked) is None
    assert not revoked.is_revoked(session, NOW + timedelta(hours=7))
    assert len(revoked) == 0


@pytest.mark.parametrize(
    "token",
    [
        None,
        "",
        "sin-punto",
        "a.b.c",
        "a" * 600 + "." + "b" * 43,
        "<script>." + "b" * 43,
        "abc." + "b" * 42,
    ],
)
def test_malformed_tokens_are_rejected(token) -> None:
    assert _verify(token) is None


def _signed(payload: object) -> str:
    body = base64.urlsafe_b64encode(json.dumps(payload).encode()).rstrip(b"=").decode()
    return f"{body}.{ss._mac(KEY, body, FP)}"


@pytest.mark.parametrize(
    "payload",
    [
        ["not", "a", "dict"],
        {"v": 2, "n": "el-paisa", "r": "staff", "t": 1, "x": "n"},
        {"v": 1, "n": "el-paisa", "r": "staff", "t": "1", "x": "n"},
        {"v": 1, "n": "el-paisa", "r": "staff", "t": True, "x": "n"},
        {"v": 1, "n": "el-paisa", "r": "staff", "x": "n"},
    ],
)
def test_signed_but_malformed_payload_is_rejected(payload) -> None:
    assert _verify(_signed(payload)) is None


def test_signed_garbage_body_is_rejected() -> None:
    body = "bm90LWpzb24"  # "not-json"
    assert _verify(f"{body}.{ss._mac(KEY, body, FP)}") is None


def test_remaining_seconds() -> None:
    session, _ = ss.issue(KEY, "el-paisa", "staff", FP, NOW)
    assert ss.remaining_seconds(session, NOW) == 6 * 3600
    assert ss.remaining_seconds(session, NOW + timedelta(hours=5)) == 3600
    assert ss.remaining_seconds(session, NOW + timedelta(hours=8)) == 0


def test_signing_key_needs_a_secret() -> None:
    with pytest.raises(ss.SessionKeyError):
        ss.signing_key("", "")
    assert ss.signing_key("a", "b") != ss.signing_key("a", "c")
    assert len(KEY) == 32


def test_fingerprint_is_keyed_so_a_short_pin_cannot_be_guessed_from_it() -> None:
    a = ss.credential_fingerprint(KEY, DEFAULT_SLUG, "staff", "1111")
    b = ss.credential_fingerprint(ss.signing_key("x"), DEFAULT_SLUG, "staff", "1111")
    assert a != b and "1111" not in a and len(a) == 32


def test_cookie_name_is_per_business_and_profile() -> None:
    assert ss.cookie_name("el-paisa", "staff") == "sava_fid_staff_el-paisa"
    assert ss.cookie_name("el-paisa", "admin") != ss.cookie_name("el-paisa", "staff")
    for slug, role in [("El Paisa", "staff"), ("x;y", "staff"), ("ok", "a=b"), ("", "staff")]:
        with pytest.raises(ValueError):
            ss.cookie_name(slug, role)


def test_cookie_scripts_are_safe() -> None:
    _, token = ss.issue(KEY, "el-paisa", "staff", FP, NOW)
    name = ss.cookie_name("el-paisa", "staff")
    script = ss.set_cookie_script(name, token, 21_600)
    assert f"{name}={token}; path=/; max-age=21600; SameSite=Lax" in script
    assert "Secure" in script and "https:" in script
    assert "max-age=0" in ss.set_cookie_script(name, token, -5)
    gone = ss.delete_cookie_script(name)
    assert f"{name}=; path=/; max-age=0; SameSite=Lax" in gone
    with pytest.raises(ValueError):
        ss.set_cookie_script(name, "x';alert(1);//." + "b" * 43, 10)
    with pytest.raises(ValueError):
        ss.set_cookie_script("other", token, 10)
    with pytest.raises(ValueError):
        ss.delete_cookie_script("x'; alert(1)")


# ------------------------------------------------------------------ directory fingerprints
def _directory(store: MemoryBlobStore | None = None) -> TenantDirectory:
    default = Tenant(slug=DEFAULT_SLUG, name="SAVA", data_path="data/loyalty.xlsx")
    return TenantDirectory(
        store if store is not None else MemoryBlobStore(),
        default,
        system_clock,
        data_dir="data",
        default_pins=("1111", "2222"),
        cache_seconds=0,
    )


def test_directory_fingerprint_follows_the_pin() -> None:
    directory = _directory()
    made = directory.create("El Paisa", "el-paisa")
    staff = directory.session_fingerprint("el-paisa", "staff", KEY)
    admin = directory.session_fingerprint("el-paisa", "admin", KEY)
    assert staff and admin and staff != admin
    assert made.staff_pin not in staff
    directory.reset_pins("el-paisa")
    assert directory.session_fingerprint("el-paisa", "staff", KEY) != staff


def test_directory_fingerprint_none_when_it_cannot_log_in() -> None:
    directory = _directory()
    directory.create("El Paisa", "el-paisa")
    assert directory.session_fingerprint("el-paisa", "master", KEY) is None
    assert directory.session_fingerprint("no-existe", "staff", KEY) is None
    directory.set_active("el-paisa", False)
    assert directory.session_fingerprint("el-paisa", "staff", KEY) is None


def test_default_business_fingerprint_uses_the_secret_pins() -> None:
    directory = _directory()
    fp = directory.session_fingerprint(DEFAULT_SLUG, "staff", KEY)
    assert fp == ss.credential_fingerprint(KEY, DEFAULT_SLUG, "staff", "1111")
    empty = TenantDirectory(
        None,
        Tenant(slug=DEFAULT_SLUG, name="SAVA", data_path="d.xlsx"),
        system_clock,
        data_dir="",
        default_pins=("", ""),
    )
    assert empty.session_fingerprint(DEFAULT_SLUG, "staff", KEY) is None


def test_token_of_one_business_never_opens_another_through_the_directory() -> None:
    directory = _directory()
    directory.create("Uno", "uno-1", staff_pin="482913", admin_pin="71940362")
    directory.create("Dos", "dos-2", staff_pin="482913", admin_pin="71940362")  # same PINs
    fp_uno = directory.session_fingerprint("uno-1", "staff", KEY)
    fp_dos = directory.session_fingerprint("dos-2", "staff", KEY)
    assert fp_uno != fp_dos
    _, token = ss.issue(KEY, "uno-1", "staff", fp_uno, NOW)
    assert _verify(token, slug="uno-1", fp=fp_uno) is not None
    assert _verify(token, slug="dos-2", fp=fp_dos) is None
