from datetime import date

from app.irs.validator import validate_form_7004
from app.models import Form7004ValidationRequest, UsAddress


def _base_request(**overrides) -> Form7004ValidationRequest:
    data = {
        "entity_name": "Acme Ventures LLC",
        "ein": "84-1234567",
        "form_code": "09",
        "tax_year": 2026,
        "address": UsAddress(
            street="100 Main St",
            city="Austin",
            state="TX",
            zip="78701",
        ),
    }
    data.update(overrides)
    return Form7004ValidationRequest(**data)


def test_valid_calendar_year_1065() -> None:
    res = validate_form_7004(_base_request(form_code="09", tax_year=2026))
    assert res.valid is True
    assert res.normalized_ein == "84-1234567"
    assert res.derived_name_control == "ACME"
    assert res.effective_name_control == "ACME"
    assert res.original_due_date == date(2027, 3, 15)
    assert res.extended_due_date == date(2027, 9, 15)
    assert res.balance_due_usd == 0.0
    assert res.errors == []


def test_valid_calendar_year_1120s_weekend_rollover() -> None:
    # Tax year 2025 -> March 15, 2026 is a Sunday -> rolls to Monday March 16, 2026
    res = validate_form_7004(_base_request(form_code="25", tax_year=2025))
    assert res.valid is True
    assert res.original_due_date == date(2026, 3, 16)
    assert res.extended_due_date == date(2026, 9, 15)


def test_c_corp_june_30_fiscal_year_special_7_month_extension() -> None:
    # IRS special rule: C-Corp (Code 12) with June 30 FYE is due Sep 15, extended 7 months to Apr 15
    res = validate_form_7004(
        _base_request(
            form_code="12",
            tax_year=2026,
            is_fiscal_year=True,
            tax_year_start=date(2025, 7, 1),
            tax_year_end=date(2026, 6, 30),
        )
    )
    assert res.valid is True
    assert res.original_due_date == date(2026, 9, 15)
    assert res.extended_due_date == date(2027, 4, 15)


def test_balance_due_rejected_in_v1_unless_covered_by_payments() -> None:
    unpaid = validate_form_7004(_base_request(form_code="12", tentative_tax_usd=2500.0, payments_and_credits_usd=0.0))
    assert unpaid.valid is False
    assert any(e.code == "BALANCE_DUE_NOT_SUPPORTED_IN_V1" for e in unpaid.errors)

    covered = validate_form_7004(
        _base_request(form_code="12", tentative_tax_usd=2500.0, payments_and_credits_usd=2500.0)
    )
    assert covered.valid is True
    assert covered.balance_due_usd == 0.0


def test_address_mef_limits_and_state_zip_validation() -> None:
    bad_addr = UsAddress(
        street="123456789012345678901234567890123456",  # 36 chars > 35
        city="A Very Very Very Long City Name",        # > 22 chars
        state="ZZ",
        zip="00000",
    )
    res = validate_form_7004(_base_request(address=bad_addr))
    assert res.valid is False
    codes = {e.code for e in res.errors}
    assert {
        "INVALID_STREET_LENGTH",
        "INVALID_CITY_LENGTH",
        "INVALID_US_STATE",
        "INVALID_ZIP_CODE",
    }.issubset(codes)


def test_name_control_override_warns_when_different() -> None:
    res = validate_form_7004(_base_request(name_control="VENT"))
    assert res.valid is True
    assert res.derived_name_control == "ACME"
    assert res.effective_name_control == "VENT"
    assert any("R0000-900-01" in w for w in res.warnings)
