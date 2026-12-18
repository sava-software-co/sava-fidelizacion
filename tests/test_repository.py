from __future__ import annotations

from datetime import timedelta
from typing import Any

import pytest

from sava_loyalty.models import AuthCode, Business, Customer, Redemption, Stamp
from sava_loyalty.repository import (
    TABLES,
    ExcelRepository,
    GoogleSheetsRepository,
    InMemoryRepository,
    Repository,
)
from sava_loyalty.services import LoyaltyService
from tests.conftest import PEPPER, STAFF_PIN, START, FrozenClock


class FakeWorksheet:
    """Minimal gspread.Worksheet double (UNFORMATTED_VALUE keeps native types)."""

    def __init__(self, title: str) -> None:
        self.title = title
        self.rows: list[list[Any]] = []

    def get_all_values(self, value_render_option: str | None = None) -> list[list[Any]]:
        return [list(r) for r in self.rows]

    def append_row(self, values: list[Any], value_input_option: str = "RAW") -> None:
        assert value_input_option == "RAW"
        self.rows.append(list(values))

    def update(self, values: list[list[Any]], range_name: str, value_input_option: str) -> None:
        assert value_input_option == "RAW"
        row_no = int(range_name.split(":")[0][1:])
        self.rows[row_no - 1] = list(values[0])

    def delete_rows(self, index: int) -> None:
        del self.rows[index - 1]


class FakeSpreadsheet:
    def __init__(self) -> None:
        self.sheets: dict[str, FakeWorksheet] = {}

    def worksheets(self) -> list[FakeWorksheet]:
        return list(self.sheets.values())

    def add_worksheet(self, title: str, rows: int, cols: int) -> FakeWorksheet:
        self.sheets[title] = FakeWorksheet(title)
        return self.sheets[title]


@pytest.fixture(params=["memory", "excel", "gsheets", "github"])
def any_repo(request, tmp_path):
    if request.param == "memory":
        return InMemoryRepository()
    if request.param == "excel":
        return ExcelRepository(tmp_path / "data" / "loyalty.xlsx")
    if request.param == "github":
        from sava_loyalty.github_store import GitHubRepository
        from tests.test_github_store import FakeClient

        return GitHubRepository(FakeClient(), read_cache_seconds=0)
    return GoogleSheetsRepository(FakeSpreadsheet())


def make_customer(name: str = "Ana", phone: str = "+573001234567") -> Customer:
    return Customer(
        id="c1", name=name, phone_e164=phone, created_at=START, data_consent=True, consent_at=START
    )


def test_implements_protocol(any_repo) -> None:
    assert isinstance(any_repo, Repository)


def test_business_roundtrip_and_update(any_repo) -> None:
    assert any_repo.get_business() is None
    b = Business(id="b", name="Mi Negocio", whatsapp="3001234567", payment_url="https://p.co/x")
    any_repo.save_business(b)
    assert any_repo.get_business() == b
    updated = Business(id="b", name="Otro nombre", code_ttl_minutes=15)
    any_repo.save_business(updated)
    assert any_repo.get_business() == updated


def test_entities_roundtrip(any_repo, barber: LoyaltyService = None) -> None:
    svc = LoyaltyService(any_repo, FrozenClock(), staff_pin=STAFF_PIN, code_pepper=PEPPER)
    business = Business(id="b", name="Barbería")
    svc.save_business(business)
    rule = svc.create_rule(
        business,
        rule_type="purchase",
        stamps_required=5,
        reward_description="Premio",
        min_purchase_cop=50_000,
        stamp_expiry_days=120,
    )
    assert any_repo.get_rule(rule.id) == rule
    assert any_repo.list_rules() == [rule]
    assert any_repo.get_business().active_rule_id == rule.id

    customer = make_customer()
    any_repo.add_customer(customer)
    assert any_repo.get_customer_by_phone("+573001234567") == customer
    assert any_repo.get_customer_by_phone("+573009999999") is None

    stamp = Stamp(
        id="s1",
        customer_id="c1",
        rule_id=rule.id,
        created_at=START,
        auth_code_id="a",
        amount_cop=60_000,
    )
    visit = Stamp(id="s2", customer_id="c2", rule_id=rule.id, created_at=START, auth_code_id="a")
    any_repo.add_stamp(stamp)
    any_repo.add_stamp(visit)
    assert any_repo.list_stamps("c1") == [stamp]
    assert len(any_repo.list_stamps()) == 2
    assert any_repo.list_stamps("c2")[0].amount_cop is None

    code = AuthCode(
        id="k1", code_hash="00e5", created_at=START, expires_at=START + timedelta(minutes=10)
    )
    any_repo.add_auth_code(code)
    assert any_repo.get_auth_code_by_hash("00e5") == code
    used = AuthCode(**{**code.__dict__, "used_at": START, "used_by_customer_id": "c1"})
    any_repo.update_auth_code(used)
    assert any_repo.get_auth_code_by_hash("00e5") == used
    assert any_repo.get_auth_code_by_hash("nope") is None

    red = Redemption(
        id="r1",
        customer_id="c1",
        rule_id=rule.id,
        created_at=START,
        stamps_consumed=2,
        stamp_ids="s1;s2",
    )
    any_repo.add_redemption(red)
    assert any_repo.list_redemptions("c1") == [red]
    assert any_repo.list_redemptions("zzz") == []


def test_text_starting_with_equals_is_not_a_formula(any_repo) -> None:
    any_repo.add_customer(make_customer(name="=HYPERLINK(1)"))
    assert any_repo.list_customers()[0].name == "=HYPERLINK(1)"


def test_excel_persists_between_instances_and_has_all_sheets(tmp_path) -> None:
    path = tmp_path / "x.xlsx"
    ExcelRepository(path).add_customer(make_customer())
    reopened = ExcelRepository(path)
    assert reopened.list_customers()[0].name == "Ana"
    import openpyxl

    wb = openpyxl.load_workbook(path)
    assert set(wb.sheetnames) == set(TABLES)
    assert wb["customers"]["A1"].value == "id"
    assert wb["customers"]["C2"].data_type == "s"


def test_gsheets_reuses_existing_worksheets_and_headers() -> None:
    sh = FakeSpreadsheet()
    GoogleSheetsRepository(sh)
    repo = GoogleSheetsRepository(sh)  # second start must not duplicate headers
    assert sh.sheets["customers"].rows == [TABLES["customers"]]
    repo.add_customer(make_customer())
    assert len(sh.sheets["customers"].rows) == 2


def test_gsheets_from_service_account_uses_gspread(monkeypatch) -> None:
    import gspread

    seen = {}

    class Client:
        def open_by_key(self, key):
            seen["key"] = key
            return FakeSpreadsheet()

    monkeypatch.setattr(gspread, "service_account_from_dict", lambda info: Client())
    GoogleSheetsRepository.from_service_account({"type": "service_account"}, "SHEET123")
    assert seen["key"] == "SHEET123"
