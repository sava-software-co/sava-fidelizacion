"""Tenant registry: slugs, hashed PINs, isolation rules and optimistic locking."""

from __future__ import annotations

import pytest

from sava_loyalty.tenants import (
    DEFAULT_SLUG,
    LocalBlobStore,
    MemoryBlobStore,
    StoreConflictError,
    Tenant,
    TenantDirectory,
    TenantError,
    check_pin_hash,
    created_label,
    dump_registry,
    generate_pin,
    hash_pin,
    is_valid_slug,
    parse_registry,
    suggest_slug,
)

DEFAULT = Tenant(slug=DEFAULT_SLUG, name="SAVA", data_path="data/loyalty.xlsx", is_default=True)


@pytest.fixture
def directory(clock) -> TenantDirectory:
    return TenantDirectory(
        MemoryBlobStore(), DEFAULT, clock, data_dir="data", default_pins=("1111", "2222")
    )


def test_slugs() -> None:
    assert is_valid_slug("barberia-el-paisa")
    for bad in ("", "a", "-x1", "x1-", "Con-Mayus", "con espacio", "a" * 33, "ñandu", "../x"):
        assert not is_valid_slug(bad)
    assert suggest_slug("  Barbería  El Paisa! ") == "barberia-el-paisa"


def test_pin_hash_round_trip_and_rejects() -> None:
    stored = hash_pin("482913", iterations=1000)
    assert stored.startswith("pbkdf2_sha256$1000$")
    assert "482913" not in stored
    assert check_pin_hash("482913", stored)
    assert not check_pin_hash("482914", stored)
    assert not check_pin_hash("", stored)
    assert not check_pin_hash("482913", "")
    assert not check_pin_hash("482913", "md5$1$x$y")
    assert not check_pin_hash("482913", "garbage")
    assert hash_pin("482913") != hash_pin("482913")  # random salt
    with pytest.raises(TenantError):
        hash_pin("")


def test_generated_pins_are_numeric_and_not_trivial() -> None:
    for _ in range(200):
        pin = generate_pin(6)
        assert len(pin) == 6 and pin.isdigit()
        assert len(set(pin)) > 1 and pin not in "0123456789" and pin not in "9876543210"


def test_create_gives_own_file_and_hashed_pins(directory: TenantDirectory) -> None:
    made = directory.create("Barbería El Paisa", "el-paisa", nfc_enabled=True)
    t = made.tenant
    assert t.data_path == "data/negocios/el-paisa.xlsx"
    assert t.nfc_enabled and t.active and not t.is_default
    assert len(made.staff_pin) == 6 and len(made.admin_pin) == 8
    raw = directory._store.get_file()[0].decode()
    assert made.staff_pin not in raw and made.admin_pin not in raw
    assert directory.check_pin("el-paisa", "staff", made.staff_pin)
    assert directory.check_pin("el-paisa", "admin", made.admin_pin)
    assert not directory.check_pin("el-paisa", "admin", made.staff_pin)
    # the main business's PINs never open another business, and vice versa
    assert not directory.check_pin("el-paisa", "staff", "1111")
    assert not directory.check_pin(DEFAULT_SLUG, "staff", made.staff_pin)
    assert directory.check_pin(DEFAULT_SLUG, "staff", "1111")
    assert directory.check_pin(DEFAULT_SLUG, "admin", "2222")
    assert [x.slug for x in directory.all()] == [DEFAULT_SLUG, "el-paisa"]


def test_create_with_chosen_pins(directory: TenantDirectory) -> None:
    made = directory.create("Uno", "uno-1", staff_pin="482913", admin_pin="71940362")
    assert (made.staff_pin, made.admin_pin) == ("482913", "71940362")
    assert directory.check_pin("uno-1", "staff", "482913")
    assert directory.check_pin("uno-1", "admin", "71940362")
    assert not directory.check_pin("uno-1", "admin", "482913")
    raw = directory._store.get_file()[0].decode()
    assert "482913" not in raw and "71940362" not in raw  # only salted hashes are stored


def test_one_chosen_pin_and_one_generated(directory: TenantDirectory) -> None:
    only_staff = directory.create("Uno", "uno-1", staff_pin="482913")
    assert only_staff.staff_pin == "482913"
    assert len(only_staff.admin_pin) == 8 and only_staff.admin_pin.isdigit()
    only_admin = directory.create("Dos", "dos-2", admin_pin="71940362")
    assert only_admin.admin_pin == "71940362"
    assert len(only_admin.staff_pin) == 6


def test_chosen_pins_are_validated(directory: TenantDirectory) -> None:
    for bad in ("12345", "1" * 13, "abc123", "48 2913", "٣٤٥٦٧٨", "111111", "123456", "654321"):
        with pytest.raises(TenantError, match="mostrador"):
            directory.create("Uno", "uno-1", staff_pin=bad)
    with pytest.raises(TenantError, match="administración"):
        directory.create("Uno", "uno-1", admin_pin="1234")
    assert directory.others() == []  # nothing was created by the failed attempts


def test_generated_pin_never_equals_the_chosen_one(directory: TenantDirectory, monkeypatch) -> None:
    from sava_loyalty import tenants

    # the first generated admin PIN collides with the chosen staff PIN: it must be drawn again
    values = iter(["48291370", "71940362"])
    monkeypatch.setattr(tenants, "generate_pin", lambda digits: next(values))
    assert tenants.choose_pins(staff_pin="48291370") == ("48291370", "71940362")


def test_same_pin_for_both_roles_when_typed_twice(directory: TenantDirectory) -> None:
    made = directory.create("Uno", "uno-1", staff_pin="482913", admin_pin="482913")
    assert made.staff_pin == made.admin_pin == "482913"
    directory.reset_pins("uno-1", staff_pin="593018", admin_pin="593018")
    for role in ("staff", "admin"):
        assert directory.check_pin("uno-1", role, "593018")
        assert not directory.check_pin("uno-1", role, "482913")


def test_reset_with_chosen_pins(directory: TenantDirectory) -> None:
    directory.create("Uno", "uno-1")
    made = directory.reset_pins("uno-1", staff_pin="593018", admin_pin="40817259")
    assert directory.check_pin("uno-1", "staff", "593018")
    assert directory.check_pin("uno-1", "admin", "40817259")
    assert (made.staff_pin, made.admin_pin) == ("593018", "40817259")
    with pytest.raises(TenantError):
        directory.reset_pins("uno-1", staff_pin="111111")
    assert directory.check_pin("uno-1", "staff", "593018")  # a rejected reset changes nothing


def test_create_rejects_bad_input(directory: TenantDirectory) -> None:
    directory.create("Uno", "uno-1")
    with pytest.raises(TenantError, match="Ya existe"):
        directory.create("Otro", "uno-1")
    with pytest.raises(TenantError, match="reservado"):
        directory.create("SAVA", DEFAULT_SLUG)
    with pytest.raises(TenantError, match="enlace"):
        directory.create("Malo", "Malo Slug")
    with pytest.raises(TenantError, match="nombre"):
        directory.create(" ", "vacio")


def test_resolve(directory: TenantDirectory) -> None:
    directory.create("Uno", "uno-1")
    assert directory.resolve(None).is_default
    assert directory.resolve("  ").is_default
    assert directory.resolve(DEFAULT_SLUG).is_default
    assert directory.resolve("UNO-1").slug == "uno-1"
    assert directory.resolve("no-existe") is None
    assert directory.resolve("../../etc") is None


def test_reset_pause_and_nfc(directory: TenantDirectory) -> None:
    made = directory.create("Uno", "uno-1")
    again = directory.reset_pins("uno-1")
    assert not directory.check_pin("uno-1", "staff", made.staff_pin) or (
        made.staff_pin == again.staff_pin
    )
    assert directory.check_pin("uno-1", "staff", again.staff_pin)
    directory.set_active("uno-1", False)
    assert not directory.get("uno-1").active
    assert not directory.check_pin("uno-1", "staff", again.staff_pin)  # paused: nobody logs in
    directory.set_active("uno-1", True)
    assert directory.set_nfc("uno-1", True).nfc_enabled
    with pytest.raises(TenantError):
        directory.reset_pins(DEFAULT_SLUG)
    with pytest.raises(TenantError):
        directory.set_active("no-existe", False)


def test_conflicting_write_is_retried(clock) -> None:
    class Flaky(MemoryBlobStore):
        fails = 1

        def put_file(self, content, sha, message):
            if self.fails:
                self.fails -= 1
                raise StoreConflictError(message)
            return super().put_file(content, sha, message)

    d = TenantDirectory(Flaky(), DEFAULT, clock, data_dir="data", default_pins=("1", "2"))
    d.create("Uno", "uno-1")
    assert d.get("uno-1") is not None


def test_concurrent_creators_never_lose_a_business(clock) -> None:
    store = MemoryBlobStore()
    a = TenantDirectory(store, DEFAULT, clock, data_dir="data", default_pins=("1", "2"))
    b = TenantDirectory(store, DEFAULT, clock, data_dir="data", default_pins=("1", "2"))
    a.create("Uno", "uno-1")
    b.create("Dos", "dos-2")  # b read fresh data on write: "uno-1" is kept
    a.invalidate()
    assert {t.slug for t in a.others()} == {"uno-1", "dos-2"}


def test_registry_parsing() -> None:
    assert parse_registry(None) == []
    with pytest.raises(TenantError):
        parse_registry(b"{not json")
    with pytest.raises(TenantError):
        parse_registry(b'{"tenants": [{"slug": "../x"}]}')
    sneaky = dump_registry([Tenant(slug=DEFAULT_SLUG, name="x", data_path="otro.xlsx")])
    assert parse_registry(sneaky) == []  # the main business can never be redefined in the file


def test_without_store_only_default(clock) -> None:
    d = TenantDirectory(None, DEFAULT, clock, data_dir="", default_pins=("1", "2"))
    assert not d.supports_many
    assert d.all() == [d.default]
    assert d.data_path_for("x-1") == "negocios/x-1.xlsx"
    with pytest.raises(TenantError):
        d.create("Uno", "uno-1")


def test_local_store(tmp_path, clock) -> None:
    store = LocalBlobStore(tmp_path / "sub" / "negocios.json")
    d = TenantDirectory(store, DEFAULT, clock, data_dir=str(tmp_path), default_pins=("1", "2"))
    made = d.create("Uno", "uno-1")
    assert made.tenant.data_path == f"{tmp_path}/negocios/uno-1.xlsx"
    with pytest.raises(StoreConflictError):
        store.put_file(b"x", "stale", "m")
    assert created_label(made.tenant) == "01/12/2026"
    assert created_label(Tenant(slug="ab1", name="x", data_path="y")) == ""


def test_registry_cannot_point_a_business_at_another_file(clock) -> None:
    store = MemoryBlobStore()
    tampered = Tenant(slug="uno-1", name="Uno", data_path="data/loyalty.xlsx")
    store.put_file(dump_registry([tampered]), None, "m")
    d = TenantDirectory(store, DEFAULT, clock, data_dir="data", default_pins=("1", "2"))
    assert d.get("uno-1").data_path == "data/negocios/uno-1.xlsx"


def test_sales_demos_without_pins_open_with_the_apps_pins(clock) -> None:
    store = MemoryBlobStore()
    slugs = ("perfumes-demo", "celulares-demo", "cliente-real")
    store.put_file(dump_registry([Tenant(s, s, "") for s in slugs]), None, "x")
    shared = TenantDirectory(store, DEFAULT, clock, data_dir="data", default_pins=("1111", "2222"))
    for demo in slugs[:2]:
        assert shared.check_pin(demo, "staff", "1111") and shared.check_pin(demo, "admin", "2222")
        assert not shared.check_pin(demo, "staff", "2222") and not shared.check_pin(
            demo, "admin", ""
        )
    for role, pin in (("staff", "1111"), ("admin", "2222"), ("staff", "")):
        assert not shared.check_pin("cliente-real", role, pin)  # a client without PINs stays closed
    own = shared.reset_pins("perfumes-demo")
    assert not shared.check_pin("perfumes-demo", "staff", "1111")  # its own PIN wins again
    assert shared.check_pin("perfumes-demo", "staff", own.staff_pin)


def test_a_short_outage_keeps_the_last_good_list_of_businesses(tmp_path) -> None:
    from sava_loyalty.github_store import GitHubError, TransientGitHubError
    from tests.conftest import FrozenClock

    store = LocalBlobStore(tmp_path / "negocios.json")
    directory = TenantDirectory(
        store,
        Tenant(slug=DEFAULT_SLUG, name="SAVA", data_path="x.xlsx", is_default=True),
        FrozenClock(),
        data_dir="data",
        default_pins=("1111", "2222"),
        cache_seconds=0,
    )
    directory.create("Café Dos", "cafe-dos")
    assert directory.get("cafe-dos") is not None

    def fail(error):
        def get_file():
            raise error

        return get_file

    store.get_file = fail(TransientGitHubError("sin conexión"))
    assert directory.get("cafe-dos") is not None
    store.get_file = fail(GitHubError("token rechazado"))  # a real problem is not hidden
    with pytest.raises(GitHubError):
        directory.get("cafe-dos")
