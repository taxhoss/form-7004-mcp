"""Stateless IRS Form 7004 validator and due-date calculator."""

import calendar
import re
from datetime import date, timedelta

from app.irs.ein import validate_ein
from app.irs.name_control import derive_business_name_control, validate_name_control_override
from app.models import (
    Form7004ValidationRequest,
    Form7004ValidationResponse,
    ValidationIssue,
)

SUPPORTED_FORM_CODES: dict[str, dict[str, str | int]] = {
    "09": {
        "label": "Form 1065 (U.S. Return of Partnership Income)",
        "months_after_year_end": 3,
        "extension_months": 6,
    },
    "25": {
        "label": "Form 1120-S (U.S. Income Tax Return for an S Corporation)",
        "months_after_year_end": 3,
        "extension_months": 6,
    },
    "12": {
        "label": "Form 1120 (U.S. Corporation Income Tax Return)",
        "months_after_year_end": 4,
        "extension_months": 6,
    },
}

VALID_US_STATES: frozenset[str] = frozenset(
    {
        "AL", "AK", "AZ", "AR", "CA", "CO", "CT", "DE", "DC", "FL",
        "GA", "HI", "ID", "IL", "IN", "IA", "KS", "KY", "LA", "ME",
        "MD", "MA", "MI", "MN", "MS", "MO", "MT", "NE", "NV", "NH",
        "NJ", "NM", "NY", "NC", "ND", "OH", "OK", "OR", "PA", "RI",
        "SC", "SD", "TN", "TX", "UT", "VT", "VA", "WA", "WV", "WI",
        "WY",
        # US territories & military APO/FPO codes accepted by IRS MeF
        "PR", "VI", "GU", "AS", "MP", "AA", "AE", "AP",
    }
)

# IRS MeF BusinessNameLine1Txt / Address allowed printable characters
_MEF_BUSINESS_NAME_RE = re.compile(r"^[A-Za-z0-9 &'\-.,/()]+$")
_ZIP_RE = re.compile(r"^\s*(\d{5})(?:-?(\d{4}))?\s*$")

MIN_TAX_YEAR = 2025
MAX_TAX_YEAR = 2027


def _add_months_15th(period_end: date, months: int) -> date:
    """Return the 15th day of the month that is `months` after `period_end`."""
    total_months = (period_end.year * 12 + (period_end.month - 1)) + months
    year = total_months // 12
    month = (total_months % 12) + 1
    return date(year, month, 15)


def _roll_weekend_to_monday(target: date) -> date:
    """Under IRC §7503, if a due date falls on Saturday or Sunday, it rolls to Monday."""
    if target.weekday() == 5:  # Saturday
        return target + timedelta(days=2)
    if target.weekday() == 6:  # Sunday
        return target + timedelta(days=1)
    return target


def calculate_due_dates(form_code: str, period_end: date) -> tuple[date, date]:
    """
    Calculate statutory original due date and Form 7004 extended due date.

    Includes the IRC §6081 / Form 7004 special rule for June 30 fiscal year-end
    C-Corporations (Form 1120): due 15th day of the 3rd month (Sep 15) with a
    7-month automatic extension (Apr 15).
    """
    spec = SUPPORTED_FORM_CODES[form_code]
    months_after = int(spec["months_after_year_end"])
    ext_months = int(spec["extension_months"])

    # Special IRS rule: C-Corp (Form 1120) with June 30 fiscal year-end
    if form_code == "12" and period_end.month == 6 and period_end.day == 30:
        months_after = 3
        ext_months = 7

    original_due = _roll_weekend_to_monday(_add_months_15th(period_end, months_after))
    extended_due = _roll_weekend_to_monday(_add_months_15th(period_end, months_after + ext_months))
    return original_due, extended_due


def validate_form_7004(req: Form7004ValidationRequest) -> Form7004ValidationResponse:
    """
    Statelessly validate all fields required for an IRS Form 7004 e-file submission.
    Persists zero PII.
    """
    errors: list[ValidationIssue] = []
    warnings: list[str] = []

    # 1. Entity Name
    entity_name = req.entity_name.strip()
    if len(entity_name) < 2 or len(entity_name) > 75:
        errors.append(
            ValidationIssue(
                field="entity_name",
                code="INVALID_ENTITY_NAME_LENGTH",
                message="Entity name must be between 2 and 75 characters (IRS MeF BusinessNameLine1Txt limit).",
            )
        )
    elif not _MEF_BUSINESS_NAME_RE.match(entity_name):
        warnings.append(
            "Entity name contains special characters that may be stripped or rejected by IRS MeF XML schemas. "
            "Use standard ASCII letters, numbers, spaces, '&', or '-'."
        )

    # 2. Form Code
    form_code = req.form_code.strip()
    form_label: str | None = None
    if form_code not in SUPPORTED_FORM_CODES:
        errors.append(
            ValidationIssue(
                field="form_code",
                code="UNSUPPORTED_FORM_CODE",
                message=(
                    f"Unsupported Form 7004 code '{form_code}'. V1 supports '09' (Form 1065 Partnership), "
                    "'25' (Form 1120-S S-Corp), and '12' (Form 1120 C-Corp)."
                ),
            )
        )
    else:
        form_label = str(SUPPORTED_FORM_CODES[form_code]["label"])

    # 3. EIN
    ein_valid, normalized_ein, ein_err_code, ein_err_msg = validate_ein(req.ein)
    if not ein_valid and ein_err_code and ein_err_msg:
        errors.append(ValidationIssue(field="ein", code=ein_err_code, message=ein_err_msg))

    # 4. IRS 4-character Business Name Control
    derived_nc, nc_warnings = derive_business_name_control(entity_name, form_code=form_code)
    warnings.extend(nc_warnings)
    effective_nc = derived_nc

    if not derived_nc:
        errors.append(
            ValidationIssue(
                field="entity_name",
                code="CANNOT_DERIVE_NAME_CONTROL",
                message="Could not derive an IRS Name Control (A-Z, 0-9, -, &) from entity_name.",
            )
        )

    if req.name_control is not None and req.name_control.strip():
        nc_ok, normalized_override = validate_name_control_override(req.name_control)
        if not nc_ok:
            errors.append(
                ValidationIssue(
                    field="name_control",
                    code="INVALID_NAME_CONTROL",
                    message="IRS Name Control must be 1 to 4 uppercase characters (A-Z, 0-9, '-', or '&').",
                )
            )
        else:
            effective_nc = normalized_override
            if derived_nc and normalized_override != derived_nc:
                warnings.append(
                    f"Using caller-supplied Name Control '{normalized_override}' instead of derived "
                    f"'{derived_nc}'. Confirm this matches your IRS Letter CP-575 to avoid MeF reject R0000-900-01."
                )

    # 5. Tax Year & Fiscal Year
    period_end: date | None = None
    if req.tax_year < MIN_TAX_YEAR or req.tax_year > MAX_TAX_YEAR:
        errors.append(
            ValidationIssue(
                field="tax_year",
                code="UNSUPPORTED_TAX_YEAR",
                message=f"Tax year must be between {MIN_TAX_YEAR} and {MAX_TAX_YEAR}.",
            )
        )
    elif req.is_fiscal_year:
        if not req.tax_year_start or not req.tax_year_end:
            errors.append(
                ValidationIssue(
                    field="tax_year_start",
                    code="MISSING_FISCAL_DATES",
                    message="Fiscal year filers must provide both tax_year_start and tax_year_end (YYYY-MM-DD).",
                )
            )
        elif req.tax_year_end <= req.tax_year_start:
            errors.append(
                ValidationIssue(
                    field="tax_year_end",
                    code="INVALID_FISCAL_RANGE",
                    message="tax_year_end must be after tax_year_start.",
                )
            )
        elif (req.tax_year_end - req.tax_year_start).days > 372:
            errors.append(
                ValidationIssue(
                    field="tax_year_end",
                    code="FISCAL_YEAR_TOO_LONG",
                    message="Tax period cannot exceed 12 months (or a 52-53 week tax year).",
                )
            )
        else:
            period_end = req.tax_year_end
            # Check last day of month sanity for fiscal year
            last_day = calendar.monthrange(period_end.year, period_end.month)[1]
            if period_end.day != last_day:
                warnings.append(
                    f"Fiscal year end ({period_end.isoformat()}) is not a month-end date; confirm this is a "
                    "short tax year or 52-53 week election."
                )
    else:
        period_end = date(req.tax_year, 12, 31)

    # 6. US Address (IRS MeF limits)
    street = req.address.street.strip()
    street2 = (req.address.street2 or "").strip()
    city = req.address.city.strip()
    state = req.address.state.strip().upper()
    zip_code = req.address.zip.strip()

    if len(street) < 2 or len(street) > 35:
        errors.append(
            ValidationIssue(
                field="address.street",
                code="INVALID_STREET_LENGTH",
                message="Street address must be 2 to 35 characters (IRS MeF AddressLine1Txt limit).",
            )
        )
    if street2 and len(street2) > 35:
        errors.append(
            ValidationIssue(
                field="address.street2",
                code="INVALID_STREET2_LENGTH",
                message="Address line 2 must be at most 35 characters (IRS MeF AddressLine2Txt limit).",
            )
        )
    if len(city) < 2 or len(city) > 22:
        errors.append(
            ValidationIssue(
                field="address.city",
                code="INVALID_CITY_LENGTH",
                message="City must be 2 to 22 characters (IRS MeF CityNm limit).",
            )
        )
    if state not in VALID_US_STATES:
        errors.append(
            ValidationIssue(
                field="address.state",
                code="INVALID_US_STATE",
                message=f"'{req.address.state}' is not a valid 2-letter US state or territory code.",
            )
        )
    zip_match = _ZIP_RE.match(zip_code)
    if not zip_match or zip_match.group(1) == "00000":
        errors.append(
            ValidationIssue(
                field="address.zip",
                code="INVALID_ZIP_CODE",
                message="ZIP code must be a valid 5-digit or ZIP+4 US postal code (e.g., 78701 or 78701-1234).",
            )
        )

    # 7. Form 7004 Lines 6-8 (V1 supports $0 balance due only)
    balance_due = round(max(0.0, req.tentative_tax_usd - req.payments_and_credits_usd), 2)
    if balance_due > 0:
        errors.append(
            ValidationIssue(
                field="tentative_tax_usd",
                code="BALANCE_DUE_NOT_SUPPORTED_IN_V1",
                message=(
                    f"Balance due is ${balance_due:,.2f}. TaxHoss.com V1 supports $0 balance-due Form 7004 "
                    "extensions only (no Electronic Funds Withdrawal). Pay your tentative tax directly via "
                    "IRS Direct Pay or EFTPS, then include that amount in payments_and_credits_usd so Line 8 is $0."
                ),
            )
        )

    # 8. Due Dates
    original_due: date | None = None
    extended_due: date | None = None
    if form_code in SUPPORTED_FORM_CODES and period_end is not None:
        original_due, extended_due = calculate_due_dates(form_code, period_end)

    return Form7004ValidationResponse(
        valid=len(errors) == 0,
        normalized_ein=normalized_ein,
        derived_name_control=derived_nc,
        effective_name_control=effective_nc,
        form_label=form_label,
        original_due_date=original_due,
        extended_due_date=extended_due,
        balance_due_usd=balance_due,
        errors=errors,
        warnings=warnings,
    )
